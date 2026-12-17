"""Cold context review service behind ``deskops review`` (GC03).

This replaces the two governed ``context_review.py`` scripts with a CLI command
(plan gates-por-tipo, D10). Every run writes the evidence the ritual asks for
under ``runs/subagents/<run>/context-review/<key>/<input sha256>/attempt-N/``
(``input.md``, ``manifest.json``, ``output.md``, ``stderr.log``, ``receipt.json``)
and one ``ReviewDoc`` receipt under ``desk/reviews/``.

Modes:
  node <plan-dir> [IDS...]   review drawer dag.yaml nodes (contract + neighbours + gates)
  doc <Modelo:nombre>        cold review of any store document: composed text + one-hop neighbours
  preflight <task>           TaskDoc-only review before dispatch
  bundle <task>              cold bundle: TaskDoc + routed rituals + pills + atoms + files + validation
  status [task | plan-dir]   compare current inputs with recorded reviews; no model call
  dispose <review-id>        write the verdict on one pending receipt
  record <task> --kind K     reproduction/goldens/owner receipt from operator evidence; no model call

Caps (owner, D9): an unchanged input is not reviewed again; ``--max-attempts``
(default 2) refuses another *good* attempt on the same key unless ``--force`` with
``--reason``. Transport failures (non-zero exit, timeout, or output without the
``REFORMULACION`` section) do not count against the cap and are recorded as
``technical_ok: false`` with a ``verdict: incomplete`` / ``reason: technical``
receipt, kept separate from comprehension findings (ritual step 5).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import yaml
from sldb.api import doc_status, extract_payload

from deskops.core import doc_access
from deskops.core.config import DeskConfig
from deskops.core.effects import ContractSha256, ProcessRunner
from deskops.core.errors import DomainError, UsageError
from deskops.core.models import BoardDoc, ReviewDoc, RuntimeProfileDoc, TaskDoc
from deskops.core.util import _coerce_list, _now

# The verified reviewer profile from desk/rituals/context-review.md step 3 (D4).
SYSTEM = (
    "Revisor barato aislado de un encargo de planificación. Trabajas solo con el input explícito: "
    "sin herramientas, historial ni otras fuentes. No ejecutas nada. Responde en español con estas "
    "secciones exactas: REFORMULACION (propósito, resultado, repo, límites), AMBIGUEDADES (numeradas, "
    'cada una con cita textual del input y qué obligaría a inventar; escribe "ninguna" si no hay), '
    "DRY-RUN (lecturas, cambios previstos, dependencias y validaciones futuras, sin ejecutar), "
    "FUTURO (lo que produce otro nodo o decide un humano, no ambigüedad). "
    "REFORMULACION describe el encargo del nodo, no esta revisión. DRY-RUN describe cómo lo ejecutaría "
    "un ejecutor futuro, hipotéticamente y sin ejecutar nada. Si el nodo es un agregado o paquete no "
    "ejecutable, dilo y además recorre cómo lo cumplen sus hijos, qué transfiere cada uno al siguiente "
    "y cómo se valida el resultado conjunto. Máximo 350 palabras."
)
SELECTION = "deepseek-flash: perfil barato verificado en esta máquina por ritual-context-review (D4)"
MODEL = "deepseek/deepseek-flash"
DEFAULT_ENGINE = "runtime-pi-deepseek-flash"
CLAUDE_SELECTION = "claude: perfil RuntimeProfileDoc de claude para cuando pi no está disponible"
# claude -p isolation for the reviewer (flags read from `claude --help`, 2.1.x): no built-in
# tools, no persisted session, no MCP servers, no skills/slash commands, no user/project/local
# settings (that also drops CLAUDE.md and AGENTS.md context) and no auto-memory.
CLAUDE_ISOLATION: tuple[tuple[str, ...], ...] = (
    ("--tools", ""),
    ("--no-session-persistence",),
    ("--strict-mcp-config",),
    ("--disable-slash-commands",),
    ("--setting-sources", ""),
    ("--settings", '{"autoMemoryEnabled":false}'),
)
TIMEOUT = 900
# Receipts ``deskops review record`` writes by hand (no model call); the others come from their command.
# Kinds an operator records by hand. ``preflight`` and ``bundle`` also come from their own
# model review; a hand-recorded one keeps ``engine: human`` so it never reads as a model review.
RECORD_KINDS = ("reproduction", "goldens", "owner", "preflight", "bundle")

# Recorded by hand, ``preflight`` and ``bundle`` name their operator (``--operator``) and say
# why no model reviewed them. They never activate a task: the activation rules require
# ``engine != "human"`` (N9). A desk without a real model declares a stub RuntimeProfileDoc instead.
HUMAN_REVIEW_KINDS = ("preflight", "bundle")
NO_MODEL_REASON = "no model available"

KEEP = (
    "id",
    "title",
    "kind",
    "owner_repo",
    "node_role",
    "parent_id",
    "children",
    "scope",
    "acceptance",
    "output_scope",
    "depends_on",
    "requires",
)
BASE = ["context-review-guide.md", "brief.md", "alcance.md", "decisiones.md"]


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _task_contract_text(markdown: str, contract_sha256: ContractSha256 | None = None) -> str | None:
    """The TaskDoc ``__contract__`` digest that stands for the task text in a receipt's
    ``contract_sha256`` input (the same sldb digest the dispatch contract uses); ``None`` when the
    task does not parse, so the state falls back to the whole-input comparison. The digest itself
    is computed by the injected callable (``deskops.runtime.scion`` in production; layer R1)."""
    if contract_sha256 is None:
        return None
    try:
        return contract_sha256(markdown)
    except ValueError:
        return None


class Bundle:
    """Accumulates the explicit input.md parts and their per-source hashes."""

    def __init__(self) -> None:
        self.parts: list[str] = []
        self.sources: list[dict[str, Any]] = []
        self.omitted: list[dict[str, Any]] = []

    def add(self, path: str, text: str, projection: str = "whole_file") -> None:
        self.parts.append(f"FILE:{path}\n{text.rstrip()}\n")
        self.sources.append({"path": path, "sha256": _sha(text.encode()), "projection": projection})

    def omit(self, path: str, reason: str, size: int | None = None) -> None:
        record: dict[str, Any] = {"path": path, "reason": reason}
        if size is not None:
            record["size"] = size
        self.omitted.append(record)

    def close(self, instruction: str) -> bytes:
        self.parts.append(f"FILE:instruccion\n{instruction}\n")
        return "".join(part + "\n" for part in self.parts).encode()


def _is_claude(engine: dict[str, Any]) -> bool:
    """A profile whose kind or binary is claude gets the claude argv; everything else keeps pi's."""
    if str(engine.get("kind") or "").strip() == "claude":
        return True
    return Path(str(engine.get("binary") or "")).name == "claude"


def _flag_value(argv: list[str], flag: str) -> str | None:
    """The value after ``flag`` in ``argv`` (``--flag value`` or ``--flag=value``), else None."""
    for index, item in enumerate(argv):
        if item == flag and index + 1 < len(argv):
            return argv[index + 1]
        if item.startswith(flag + "="):
            return item[len(flag) + 1 :]
    return None


def _attempt_engine(attempt_dir: Path) -> str:
    """The engine of an attempt: its manifest's ``profile``; without one, the original default engine."""
    try:
        profile = json.loads((attempt_dir / "manifest.json").read_text(encoding="utf-8")).get("profile")
    except Exception:
        profile = None
    return str(profile) if profile else DEFAULT_ENGINE


def _technical_ok(attempt_dir: Path) -> bool:
    receipt = attempt_dir / "receipt.json"
    if not receipt.exists():
        return False
    try:
        return bool(json.loads(receipt.read_text(encoding="utf-8")).get("technical_ok"))
    except Exception:
        return False


class ReviewService:
    def __init__(
        self, root: Path, runner: ProcessRunner | None = None, contract_sha256: ContractSha256 | None = None
    ) -> None:
        self.root = root.resolve()
        self.desk_root = self.root / "desk"
        self._runner = runner
        self._contract_sha256 = contract_sha256

    # ------------------------------------------------------------------ paths
    def _reviews_dir(self) -> Path:
        return self.desk_root / "reviews"

    def _evidence_root(self, run_name: str) -> Path:
        return self.root / "runs" / "subagents" / run_name / "context-review"

    def _key_attempts(self, key: str) -> list[Path]:
        base = self.root / "runs" / "subagents"
        if not base.exists():
            return []
        return sorted(base.glob(f"*/context-review/{key}/*/attempt-*"))

    def _identity(self) -> str:
        identity = (DeskConfig.load(self.desk_root).project_identity or "").strip()
        if identity and identity != "unknown-project":
            return identity
        return self.root.name

    # ------------------------------------------------------------------ engine
    def _load_engine(self, engine_id: str) -> dict[str, Any]:
        directory = self.desk_root / "runtimes"
        for path in sorted(directory.glob("*.md")) if directory.exists() else []:
            try:
                data = extract_payload(RuntimeProfileDoc, path.read_text(encoding="utf-8"))
            except Exception:
                continue
            if data.get("id") == engine_id or path.stem == engine_id:
                return data
        raise DomainError(
            f"RuntimeProfileDoc '{engine_id}' not found under {directory}; "
            f"seed it with `deskops init` / `deskops desk update --apply` or write it by hand."
        )

    def _argv(self, engine: dict[str, Any], input_path: Path, engine_id: str = "") -> list[str]:
        """The pi argv: the profile's static args, its fixed system prompt and the input as ``@<path>``.

        A profile without ``system_prompt_flag`` or ``system_prompt`` (empty or blank counts as missing)
        is refused before the model runs: without them the reviewer never sees the instructions.
        """
        missing = [key for key in ("system_prompt_flag", "system_prompt") if not str(engine.get(key) or "").strip()]
        if missing:
            profile = engine.get("id") or engine_id
            raise DomainError(
                f"RuntimeProfileDoc '{profile}': falta {missing[0]}; "
                f"sin {missing[0]} el revisor no recibe las instrucciones"
            )
        argv = [str(engine.get("binary") or "pi")]
        argv += [str(item) for item in (engine.get("extra_args") or [])]
        argv += [str(engine["system_prompt_flag"]), str(engine["system_prompt"])]
        argv.append(f"@{input_path}")
        return argv

    def _claude_argv(self, engine: dict[str, Any]) -> list[str]:
        """The claude argv: non-interactive ``-p``, the profile's model, the reviewer system prompt
        replacing claude's own, and the isolation flags; the input goes on stdin, never ``@<path>``.

        claude has no ``model`` field in RuntimeProfileDoc, so the profile carries it in
        ``extra_args`` (``--model haiku``) exactly as the pi profile does; a claude profile
        without one is refused instead of silently reviewing with claude's default model.
        """
        extra = [str(item) for item in (engine.get("extra_args") or []) if str(item) not in ("-p", "--print")]
        model_flag = str(engine.get("model_flag") or "--model")
        if _flag_value(extra, model_flag) is None:
            raise DomainError(
                f"RuntimeProfileDoc '{engine.get('id')}' (claude) names no model: add "
                f"`{model_flag} <model>` to its extra_args (e.g. `{model_flag} haiku`)."
            )
        argv = [str(engine.get("binary") or "claude"), "-p", *extra]
        argv += ["--system-prompt", str(engine.get("system_prompt") or SYSTEM)]
        for flag in CLAUDE_ISOLATION:
            if flag[0] not in argv:
                argv += list(flag)
        return argv

    def _command(
        self, engine: dict[str, Any], input_path: Path, input_data: bytes, engine_id: str = ""
    ) -> dict[str, Any]:
        """Argv, stdin and manifest facts (binary, model, isolation flags) for one review call."""
        binary = str(engine.get("binary") or "pi")
        if _is_claude(engine):
            argv = self._claude_argv(engine)
            model_flag = str(engine.get("model_flag") or "--model")
            return {
                "argv": argv,
                "stdin": input_data.decode("utf-8", errors="replace"),
                "binary": binary,
                "model": _flag_value(argv, model_flag) or "",
                "input_delivery": "stdin",
                "isolation_flags": [item for flag in CLAUDE_ISOLATION for item in flag],
                "selection_reason": CLAUDE_SELECTION,
            }
        argv = self._argv(engine, input_path, engine_id)
        extra = [str(item) for item in (engine.get("extra_args") or [])]
        return {
            "argv": argv,
            "stdin": None,
            "binary": binary,
            "model": self._pi_model(argv),
            "input_delivery": "file",
            "isolation_flags": [item for item in extra if item.startswith("--no-") or item == "--offline"],
            "selection_reason": SELECTION,
        }

    @staticmethod
    def _pi_model(argv: list[str]) -> str:
        """The model a pi argv names: ``--model`` (with ``--provider/`` in front when given), else ``MODEL``."""
        model = _flag_value(argv, "--model")
        if not model:
            return MODEL
        provider = _flag_value(argv, "--provider")
        return f"{provider}/{model}" if provider else model

    # ------------------------------------------------------------------ tasks
    def _task_path(self, task_id: str) -> Path:
        tasks_dir = self.desk_root / "tasks"
        try:
            return doc_access.resolve_document(self.root, tasks_dir, task_id, "task", recursive=False)
        except FileNotFoundError:
            raise DomainError(f"Task '{task_id}' not found under {tasks_dir}") from None

    def _resolve_task(self, selector: str) -> tuple[Path, str]:
        """The task file a selector names and the task's full id (its frontmatter ``id``, else the
        file stem). Receipts are keyed and anchored on that id, never on the selector as typed:
        ``task-cc37`` would otherwise give ``doc:<Model>:task-cc37``, a subject no rule matches."""
        task_path = self._task_path(selector)
        task_id = str(self._task_payload(task_path).get("id") or "").strip() or task_path.stem
        return task_path, task_id

    def _adr_subject(self, selector: str) -> tuple[str, str] | None:
        """``(id, doc:AtomAdrDoc:<id>)`` when ``selector`` names an ``atom.adr`` of the desk, else ``None``."""
        if not selector.startswith("atom-"):
            return None
        from deskops.core.models.adr import AtomAdrDoc

        try:
            path = doc_access.resolve_artifact_selector(self.root, "artifact.atom", self.desk_root / "atoms", selector)
            payload = doc_access.read_doc(path, AtomAdrDoc)
        except (FileNotFoundError, ValueError, DomainError):
            return None
        if payload.get("atom_type") != "atom.adr":
            return None
        return str(payload["id"]), f"doc:AtomAdrDoc:{payload['id']}"

    def _task_model(self, task_path: Path) -> str:
        store = self.root / ".sldb"
        if not store.exists():
            return "TaskDoc"
        try:
            status = doc_status(store, task_path.relative_to(self.root).as_posix())
        except Exception:
            return "TaskDoc"
        return status.model or "TaskDoc" if status.exists else "TaskDoc"

    def _task_payload(self, task_path: Path) -> dict[str, Any]:
        return extract_payload(TaskDoc, task_path.read_text(encoding="utf-8"))

    # ------------------------------------------------------------------ bundle
    def _add_task(self, bundle: Bundle, task_path: Path, task_text: str | None) -> None:
        """Add the TaskDoc to ``bundle``: its whole text, or ``task_text`` in the same position."""
        rel = task_path.relative_to(self.root).as_posix()
        bundle.add(rel, task_path.read_text(encoding="utf-8") if task_text is None else task_text)

    def _preflight_input(
        self, task_path: Path, task_id: str, *, task_text: str | None = None
    ) -> tuple[bytes, list[dict], list[dict]]:
        bundle = Bundle()
        self._add_task(bundle, task_path, task_text)
        instruction = (
            f"Preflight solo-TaskDoc de la tarea {task_id}: reformula el encargo tal como lo leería "
            "un ejecutor sin ningún otro contexto, lista ambigüedades con cita textual del input y "
            "da el DRY-RUN sin ejecutar nada. No ejecutes nada."
        )
        return bundle.close(instruction), bundle.sources, bundle.omitted

    def _resolve_pill(self, ref: str) -> Path | None:
        ref = ref.strip()
        if not ref:
            return None
        candidate = Path(ref)
        if not candidate.is_absolute():
            candidate = self.root / candidate
        if candidate.is_file():
            return candidate
        try:
            return doc_access.resolve_document(self.root, self.desk_root / "contexts", ref, "pill")
        except (FileNotFoundError, ValueError):
            return None

    def _resolve_atom(self, ref: str) -> Path | None:
        ref = ref.strip()
        if not ref:
            return None
        candidate = Path(ref)
        if not candidate.is_absolute():
            candidate = self.root / candidate
        if candidate.is_file():
            return candidate
        atom_id = ref.removeprefix("atom:")
        matches = [path for path in (self.desk_root / "atoms").rglob("*.md") if path.stem == atom_id]
        if len(matches) == 1:
            return matches[0]
        return None

    def _board_rituals(self) -> list[str]:
        board_path = self.desk_root / "tasks" / "Board.md"
        if not board_path.is_file():
            return []
        try:
            board = extract_payload(BoardDoc, board_path.read_text(encoding="utf-8"))
        except Exception:
            return []
        return [str(item) for item in (board.get("rituals") or [])]

    def _add_board_rituals(self, bundle: Bundle) -> None:
        rituals = self._board_rituals()
        if not rituals:
            bundle.omit("desk/tasks/Board.md rituals", "missing")
            return
        for ritual_ref in rituals:
            ritual_path = Path(ritual_ref)
            if not ritual_path.is_absolute():
                ritual_path = self.root / ritual_path
            if ritual_path.is_file():
                bundle.add(ritual_path.relative_to(self.root).as_posix(), ritual_path.read_text(encoding="utf-8"))
            else:
                bundle.omit(ritual_ref, "missing")

    def _add_resolved_refs(self, bundle: Bundle, refs: Any, resolver: Any) -> None:
        for ref in _coerce_list(refs):
            resolved = resolver(ref)
            if resolved is not None:
                bundle.add(resolved.relative_to(self.root).as_posix(), resolved.read_text(encoding="utf-8"))
            else:
                bundle.omit(ref, "unresolved")

    def _add_bundle_files(self, bundle: Bundle, payload: dict[str, Any]) -> None:
        for file_ref in _coerce_list(payload.get("files")):
            file_path = Path(file_ref)
            if not file_path.is_absolute():
                file_path = self.root / file_path
            if not file_path.exists():
                bundle.omit(file_ref, "missing")
                continue
            if file_path.is_dir():
                bundle.omit(file_ref, "directory")
                continue
            size = file_path.stat().st_size
            if size >= 60_000:
                bundle.omit(file_ref, "size>=60000", size=size)
                continue
            bundle.add(file_ref, file_path.read_text(encoding="utf-8", errors="replace"))

    def _bundle_input(
        self, task_path: Path, task_id: str, *, task_text: str | None = None
    ) -> tuple[bytes, list[dict], list[dict]]:
        bundle = Bundle()
        payload = self._task_payload(task_path)
        self._add_task(bundle, task_path, task_text)
        self._add_board_rituals(bundle)
        self._add_resolved_refs(bundle, payload.get("pills"), self._resolve_pill)
        self._add_resolved_refs(bundle, payload.get("atoms"), self._resolve_atom)
        self._add_bundle_files(bundle, payload)
        validation = _coerce_list(payload.get("validation"))
        validation_text = "\n".join(f"- {item}" for item in validation) if validation else "(sin validación declarada)"
        instruction = (
            f"Cold-bundle de la tarea {task_id}: con el TaskDoc, los rituales enrutados por el Board, "
            "las pills ligadas, los átomos ligados y los archivos que el TaskDoc nombra, reformula el "
            "encargo, lista ambigüedades con cita textual del input y da el DRY-RUN sin ejecutar nada. "
            "No ejecutes nada.\n\nSección de validación del TaskDoc:\n" + validation_text
        )
        return bundle.close(instruction), bundle.sources, bundle.omitted

    # ------------------------------------------------------------------ node
    def _load_dag(self, plan_dir: Path) -> tuple[dict, dict]:
        dag_path = plan_dir / "dag.yaml"
        if not dag_path.is_file():
            raise DomainError(f"No dag.yaml in plan directory {plan_dir}")
        # Legítimo: dag.yaml es el archivo de trabajo del plan en el drawer, no un documento de un store.
        try:
            dag = yaml.safe_load(dag_path.read_text(encoding="utf-8"))
        except yaml.YAMLError as exc:
            raise DomainError(f"Could not parse {dag_path}: {exc}") from exc
        nodes: dict[str, dict] = {}
        for task in dag.get("tasks") or []:
            nodes[task["id"]] = task
        for package in (dag.get("hierarchy") or {}).get("packages") or []:
            nodes[package["id"]] = package
        root = (dag.get("hierarchy") or {}).get("root")
        if root:
            nodes[root["id"]] = root
        return dag, nodes

    def _plan_nodes(self, dag: dict) -> list[str]:
        order: list[str] = []
        root = (dag.get("hierarchy") or {}).get("root")
        if root:
            order.append(root["id"])
        for package in (dag.get("hierarchy") or {}).get("packages") or []:
            order.append(package["id"])
        for task in dag.get("tasks") or []:
            order.append(task["id"])
        return list(dict.fromkeys(order))

    @staticmethod
    def _contract(node: dict) -> dict:
        return {key: node[key] for key in KEEP if key in node}

    @staticmethod
    def _dag_list(container: dict, key: str) -> list:
        return list(container.get(key) or [])

    @staticmethod
    def _package_neighbour_ids(node: dict, tasks: dict) -> list[str]:
        ids = list(node.get("children") or [])
        inside = set(ids)
        for child in ids[:]:
            ids += [x for x in (tasks.get(child) or {}).get("depends_on") or [] if x not in inside]
        return ids

    @staticmethod
    def _task_neighbour_ids(dag: dict, node: dict, node_id: str) -> list[str]:
        ids = list(node.get("depends_on") or [])
        ids += [task["id"] for task in (dag.get("tasks") or []) if node_id in (task.get("depends_on") or [])]
        ids += [node.get("parent_id") or ""]
        return ids

    @staticmethod
    def _gate_ids(dag: dict, node: dict, node_id: str) -> list[str]:
        gates = dag.get("gates") or {}
        gates_ids = list(node.get("requires") or [])
        gates_ids += [
            gate for gate, value in gates.items() if isinstance(value, dict) and value.get("produced_by") == node_id
        ]
        contract_text = str(ReviewService._contract(node))
        gates_ids += [gate for gate in gates if gate in contract_text]
        return gates_ids

    @staticmethod
    def _unique_neighbour_ids(ids: list[str], node_id: str) -> list[str]:
        return list(dict.fromkeys(item for item in ids if item and item != node_id))

    @staticmethod
    def _neighbours(dag: dict, nodes: dict, node: dict) -> tuple[list[dict], dict]:
        tasks = {task["id"]: task for task in dag.get("tasks") or []}
        packages = {package["id"] for package in (dag.get("hierarchy") or {}).get("packages") or []}
        node_id = node["id"]
        if node_id == "ROOT":
            ids = list(node.get("children") or [])
        elif node_id in packages:
            ids = ReviewService._package_neighbour_ids(node, tasks)
        else:
            ids = ReviewService._task_neighbour_ids(dag, node, node_id)
        ids = ReviewService._unique_neighbour_ids(ids, node_id)
        gates = dag.get("gates") or {}
        gates_ids = ReviewService._gate_ids(dag, node, node_id)
        neighbours = [nodes[item] for item in ids if item in nodes]
        gate_map = {gate: gates[gate] for gate in dict.fromkeys(gates_ids) if gate in gates}
        return neighbours, gate_map

    def _node_input(self, plan_dir: Path, dag: dict, nodes: dict, node: dict) -> tuple[bytes, list[dict], list[dict]]:
        bundle = Bundle()
        plan_rel = plan_dir.relative_to(self.root).as_posix()
        for rel in BASE:
            source = plan_dir / rel
            if source.is_file():
                bundle.add(f"{plan_rel}/{rel}", source.read_text(encoding="utf-8"))
            else:
                bundle.omit(f"{plan_rel}/{rel}", "missing")

        node_id = node["id"]
        # Legítimo: serializa el contrato del nodo dentro del bundle frío, no escribe ningún documento.
        bundle.add(
            f"{plan_rel}/dag.yaml#node:{node_id}",
            yaml.safe_dump(self._contract(node), allow_unicode=True, sort_keys=False),
            "node_contract",
        )
        neighbours, gates = self._neighbours(dag, nodes, node)
        for neighbour in neighbours:
            bundle.add(
                f"{plan_rel}/dag.yaml#edge:{neighbour['id']}",
                yaml.safe_dump(self._contract(neighbour), allow_unicode=True, sort_keys=False),
                "edge_contract",
            )
        if gates:
            bundle.add(
                f"{plan_rel}/dag.yaml#gates",
                yaml.safe_dump(gates, allow_unicode=True, sort_keys=False),
                "gate_contracts",
            )

        is_aggregate = node_id == "ROOT" or node_id.startswith("PK")
        instruction = (
            f"Revisa el nodo {node_id} siguiendo context-review-guide.md. "
            + (
                "Es un agregado: reformula el resultado sustantivo del paquete y da un DRY-RUN hipotético de "
                "sus hijos en orden, con entradas y salidas entre ellos y la validación conjunta. "
                if is_aggregate
                else ""
            )
            + "Los bloques edge son contratos de vecinos; no los revises. No ejecutes nada."
        )
        return bundle.close(instruction), bundle.sources, bundle.omitted

    # ------------------------------------------------------------------ doc
    def _store_for(self, store_arg: str | Path | None) -> Path:
        store = Path(store_arg) if store_arg else doc_access.store_path(self.root)
        if not store.is_absolute():
            store = self.root / store
        if not store.exists():
            raise DomainError(f"Store not found: {store} (pass --store or run inside a desk with a .sldb store)")
        return store.resolve()

    def _resolve_store_doc(self, selector: str, store_arg: str | Path | None) -> tuple[Path, str, str, Path]:
        """``(store, model, name, path)`` of ``<Modelo>:<nombre>`` in the store (exact or base model)."""
        model, sep, name = (selector or "").partition(":")
        model, name = model.strip(), name.strip()
        if not sep or not model or not name:
            raise UsageError(f"review doc expects '<Modelo>:<nombre>' (e.g. TaskCodeDoc:task-x), got {selector!r}")
        store = self._store_for(store_arg)
        from sldb.api import AmbiguousDocument, resolve_indexed_document

        try:
            hit = resolve_indexed_document(store, model, name)
        except AmbiguousDocument as exc:
            raise DomainError(f"Ambiguous document '{selector}' in store {store}: {exc}") from exc
        if hit is None:
            raise DomainError(f"Document '{selector}' not found in store {store}")
        from sldb.api import store_project_root as project_root

        raw_path = Path(hit["path"])
        doc_path = raw_path if raw_path.is_absolute() else project_root(store) / raw_path
        if not doc_path.is_file():
            raise DomainError(f"Document '{selector}' is tracked at {hit['path']} but the file is missing")
        return store, hit["model"], hit["name"], doc_path

    def _doc_label(self, path: Path) -> str:
        try:
            return path.relative_to(self.root).as_posix()
        except ValueError:
            return path.as_posix()

    def _edge_neighbour_ids(self, store: Path, model: str, name: str) -> set[tuple[str, str]]:
        from sldb.api import document_edges

        root_id = f"{model}:{name}"
        try:
            edges = document_edges(store, doc_id=root_id)
        except Exception as exc:
            raise DomainError(f"Could not read the neighbours of {root_id} from {store}: {exc}") from exc
        wanted: set[tuple[str, str]] = set()
        for edge in edges:
            other = edge.target if edge.source == root_id else edge.source
            other_model, sep, other_name = other.partition(":")
            if sep and (other_model, other_name) != (model, name):
                wanted.add((other_model, other_name))
        return wanted

    @staticmethod
    def _transclusion_neighbour_ids(indexed: list, transclusions: list[str]) -> set[tuple[str, str]]:
        wanted: set[tuple[str, str]] = set()
        for raw in transclusions:
            base = raw.split("#", 1)[0].strip()
            hits = [d for d in indexed if d["name"] == base] or [d for d in indexed if Path(d["path"]).stem == base]
            if len(hits) == 1:
                wanted.add((hits[0]["model"], hits[0]["name"]))
        return wanted

    @staticmethod
    def _resolve_neighbour_docs(store: Path, wanted: set[tuple[str, str]]) -> list[tuple[str, str, Path]]:
        from sldb.api import resolve_indexed_document
        from sldb.api import store_project_root as project_root

        found: list[tuple[str, str, Path]] = []
        for n_model, n_name in sorted(wanted):
            hit = resolve_indexed_document(store, n_model, n_name)
            if hit is None:
                continue
            raw_path = Path(hit["path"])
            path = raw_path if raw_path.is_absolute() else project_root(store) / raw_path
            if path.is_file():
                found.append((hit["model"], hit["name"], path))
        return found

    def _neighbour_docs(
        self, store: Path, model: str, name: str, transclusions: list[str]
    ) -> list[tuple[str, str, Path]]:
        """One-hop neighbours of ``model:name``: graph-edge ends plus transclusion targets, resolved."""
        from sldb.api import indexed_documents

        wanted = self._edge_neighbour_ids(store, model, name)
        wanted |= self._transclusion_neighbour_ids(indexed_documents(store), transclusions)
        return self._resolve_neighbour_docs(store, wanted)

    def _doc_input(self, store: Path, model: str, name: str, doc_path: Path) -> tuple[bytes, list[dict], list[dict]]:
        """The composed document and its one-hop neighbours, nothing else (the ``doc`` bundle)."""
        from sldb.api import compose_document

        bundle = Bundle()
        composed = compose_document(doc_path, store)
        if composed.get("missing_section"):
            raise DomainError(f"Could not compose {self._doc_label(doc_path)} from store {store}")
        bundle.add(self._doc_label(doc_path), composed["markdown"], "composed")
        for n_model, n_name, n_path in self._neighbour_docs(store, model, name, composed.get("transclusions") or []):
            neighbour = compose_document(n_path, store)
            if not neighbour.get("missing_section"):
                bundle.add(self._doc_label(n_path), neighbour["markdown"], f"neighbour:{n_model}:{n_name}")
        for raw in composed.get("unresolved") or []:
            bundle.omit(raw, "unresolved")
        instruction = (
            f"Revisión en frío del documento {model}:{name}: reformula el encargo tal como lo leería "
            "un ejecutor sin ningún otro contexto, lista ambigüedades con cita textual del input y "
            "da el DRY-RUN sin ejecutar nada. El input es solo el documento compuesto y sus vecinos "
            "a un salto. No ejecutes nada."
        )
        return bundle.close(instruction), bundle.sources, bundle.omitted

    def _find_plan_dir(self, plan_id: str) -> Path | None:
        plans_root = self.desk_root / "drawer" / "plans"
        if not plans_root.exists():
            return None
        for dag_path in sorted(plans_root.rglob("dag.yaml")):
            try:
                # Legítimo: mismo dag.yaml de trabajo del drawer (ver _load_dag).
                dag = yaml.safe_load(dag_path.read_text(encoding="utf-8"))
            except Exception:
                continue
            if isinstance(dag, dict) and dag.get("id") == plan_id:
                return dag_path.parent
        return None

    # ------------------------------------------------------------------ caps
    def _next_attempt_dir(
        self,
        run_name: str,
        key: str,
        input_sha256: str,
        max_attempts: int,
        force: bool,
        engine_id: str,
    ) -> Path | None:
        """Caps and ``unchanged`` count only the attempts of ``engine_id`` (the manifest's profile)."""
        all_attempts = self._key_attempts(key)
        same_input = [attempt for attempt in all_attempts if attempt.parent.name == input_sha256]
        attempts = [attempt for attempt in all_attempts if _attempt_engine(attempt) == engine_id]
        prior = [attempt for attempt in same_input if _attempt_engine(attempt) == engine_id]
        good = sum(1 for attempt in attempts if _technical_ok(attempt))
        if good >= max_attempts and not force:
            raise DomainError(
                f"{key}: {good} intentos ya; tope --max-attempts {max_attempts} "
                "(usa --force con --reason para re-revisar o sube --max-attempts)"
            )
        if prior and any(_technical_ok(attempt) for attempt in prior) and not force:
            return None  # unchanged input already reviewed
        out = self._evidence_root(run_name) / key / input_sha256 / f"attempt-{len(same_input) + 1}"
        out.mkdir(parents=True, exist_ok=True)
        return out

    # ------------------------------------------------------------------ run
    def _run_one(
        self,
        *,
        run_name: str,
        key: str,
        input_data: bytes,
        sources: list[dict],
        omitted: list[dict],
        engine_id: str,
        max_attempts: int,
        force: bool,
        reason: str,
        timeout: int,
        kind: str,
        subject: str,
        subject_ref: str,
        node_id: str | None,
        plan_id: str | None = None,
        contract_sha256: str = "",
    ) -> dict[str, Any]:
        input_sha256 = _sha(input_data)
        attempt_dir = self._next_attempt_dir(run_name, key, input_sha256, max_attempts, force, engine_id)
        if attempt_dir is None:
            return {"key": key, "state": "unchanged", "input_sha256": input_sha256}

        (attempt_dir / "input.md").write_bytes(input_data)
        engine = self._load_engine(engine_id)
        command = self._command(engine, attempt_dir / "input.md", input_data, engine_id)
        argv = command["argv"]
        start = _now()
        if self._runner is None:
            raise RuntimeError(
                "ReviewService needs a ProcessRunner (from deskops.runtime.process_runner, "
                "injected by deskops.operations) to run the review engine."
            )
        result = self._runner.run(
            argv,
            input=command["stdin"],
            stdin_devnull=command["stdin"] is None,
            timeout=timeout,
        )
        if result.timed_out:
            stdout, stderr, returncode = "", f"timeout after {timeout}s\n{result.stderr}", None
        else:
            stdout, stderr, returncode = result.stdout, result.stderr, result.returncode
        end = _now()

        (attempt_dir / "output.md").write_text(stdout, encoding="utf-8")
        (attempt_dir / "stderr.log").write_text(stderr, encoding="utf-8")
        technical_ok = returncode == 0 and "REFORMULACION" in stdout

        manifest: dict[str, Any] = {
            "key": key,
            "input_sha256": input_sha256,
            "argv": argv,
            "binary": command["binary"],
            "model": command["model"],
            "input_delivery": command["input_delivery"],
            "isolation_flags": command["isolation_flags"],
            "profile": engine_id,
            "selection_reason": command["selection_reason"],
            "sources": sources,
            "omitted_sources": omitted,
            "started": start,
            "finished": end,
        }
        if force and reason:
            manifest["retry_reason"] = reason
        (attempt_dir / "manifest.json").write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )

        receipt: dict[str, Any] = {
            "key": key,
            "technical_ok": technical_ok,
            "returncode": returncode,
            "input_sha256": input_sha256,
            "output_sha256": _sha(stdout.encode()),
            "start": start,
            "end": end,
        }
        (attempt_dir / "receipt.json").write_text(
            json.dumps(receipt, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )

        run_dir = attempt_dir.relative_to(self.root).as_posix()
        if technical_ok:
            verdict = "pending"
            review_reason = reason if force else ""
        else:
            verdict = "incomplete"
            review_reason = "technical"

        review_id, review_path = self._write_review(
            kind=kind,
            subject=subject,
            subject_ref=subject_ref,
            engine=engine_id,
            run_dir=run_dir,
            input_sha256=input_sha256,
            output_sha256=receipt["output_sha256"],
            verdict=verdict,
            reason=review_reason,
            node_id=node_id,
            plan_id=plan_id,
            contract_sha256=contract_sha256,
        )

        return {
            "key": key,
            "state": "reviewed" if technical_ok else "technical_failure",
            "input_sha256": input_sha256,
            "review_id": review_id,
            "review_path": review_path.relative_to(self.root).as_posix(),
            "run_dir": run_dir,
            "technical_ok": technical_ok,
        }

    def _next_review_number(self, review_dir: Path, kind: str, node: bool) -> int:
        if not review_dir.exists():
            return 1
        prefix = "node-" if node else f"{kind}-"
        matches = [path for path in review_dir.glob(f"{prefix}*.md") if path.stem.startswith(prefix)]
        return len(matches) + 1

    def _write_review(
        self,
        *,
        kind: str,
        subject: str,
        subject_ref: str,
        engine: str,
        run_dir: str,
        input_sha256: str,
        output_sha256: str,
        verdict: str,
        reason: str,
        node_id: str | None,
        plan_id: str | None = None,
        summary: str | None = None,
        actor: str | None = None,
        title: str | None = None,
        contract_sha256: str = "",
    ) -> tuple[str, Path]:
        if node_id is not None:
            node_lower = node_id.lower()
            plan_id = plan_id or (
                subject_ref.split("/dag.yaml#node:", 1)[0].rsplit("/", 1)[-1] if "/" in subject_ref else ""
            )
            review_dir = self._reviews_dir() / f"{plan_id}-{node_lower}"
            n = self._next_review_number(review_dir, kind, node=True)
            review_id = f"review-{plan_id}-{node_lower}-node-{n}"
            title = title or f"Node review of {node_id}"
        else:
            task_id = subject.rsplit(":", 1)[-1].split("@", 1)[0]
            review_dir = self._reviews_dir() / task_id
            n = self._next_review_number(review_dir, kind, node=False)
            review_id = f"review-{task_id}-{kind}-{n}"
            title = title or f"{kind.capitalize()} review of {task_id}"

        path = review_dir / (f"node-{n}.md" if node_id is not None else f"{kind}-{n}.md")
        payload: dict[str, Any] = {
            "id": review_id,
            "title": title,
            "kind": kind,
            "subject": subject,
            "subject_ref": subject_ref,
            "engine": engine,
            "actor": actor or self._identity(),
            "run_dir": run_dir,
            "input_sha256": input_sha256,
            "contract_sha256": contract_sha256,
            "output_sha256": output_sha256,
            "verdict": verdict,
            "reason": reason,
            "created_at": _now(),
            "disposed_at": "",
            "disposed_by": "",
            "summary": summary if summary is not None else f"{kind} review; engine {engine}; evidence under {run_dir}.",
            "disposition": "",
            "tags": [],
        }
        doc_access.create_doc(self.root, path, ReviewDoc, payload, review_id)
        return review_id, path

    # ------------------------------------------------------------------ record
    @staticmethod
    def _validate_record(kind: str, reason: str, operator: str | None) -> str:
        if kind not in RECORD_KINDS:
            raise UsageError(
                f"--kind {kind} is not recorded by hand; use one of {', '.join(RECORD_KINDS)} "
                "(node comes from its own review command)"
            )
        if not (reason and reason.strip()):
            raise UsageError("--reason is required")
        operator = (operator or "").strip()
        if kind in HUMAN_REVIEW_KINDS and not operator:
            raise UsageError(
                f"--kind {kind} recorded by hand requires --operator <name>: the receipt names the "
                f"human who reviewed instead of a model ({NO_MODEL_REASON})"
            )
        return operator

    def _resolve_evidence_paths(self, evidence: list[str]) -> list[str]:
        paths: list[str] = []
        for raw in evidence:
            candidate = Path(raw)
            if not candidate.is_absolute():
                candidate = self.root / candidate
            resolved = candidate.resolve()
            if not resolved.is_relative_to(self.root) or not resolved.is_file():
                raise DomainError(f"evidence not found: {raw}")
            paths.append(resolved.relative_to(self.root).as_posix())
        return sorted(set(paths))

    def _record_subject(self, task_id: str, kind: str) -> tuple[str, str]:
        adr = self._adr_subject(task_id) if kind == "owner" else None
        if adr is not None:
            return adr
        task_path, resolved_id = self._resolve_task(task_id)
        return resolved_id, f"doc:{self._task_model(task_path)}:{resolved_id}"

    def _record_summary_title(
        self, kind: str, task_id: str, operator: str, actor: str, paths: list[str]
    ) -> tuple[str, str | None]:
        summary = f"{kind} receipt recorded by {actor}; evidence: {', '.join(paths) if paths else '(none)'}"
        title: str | None = None
        if kind in HUMAN_REVIEW_KINDS:
            summary = (
                f"{kind} receipt recorded by hand by operator {operator}, not by a model review "
                f"(engine human; {NO_MODEL_REASON}); evidence: {', '.join(paths)}"
            )
            title = f"{kind.capitalize()} receipt of {task_id} by operator {operator} ({NO_MODEL_REASON})"
        return summary, title

    def _evidence_input_sha256(self, paths: list[str]) -> str:
        if not paths:
            return ""
        data = b"".join(rel.encode() + b"\n" + (self.root / rel).read_bytes() + b"\n" for rel in paths)
        return _sha(data)

    def record_receipt(
        self, task_id: str, kind: str, evidence: list[str], reason: str, operator: str | None = None
    ) -> dict[str, Any]:
        """A receipt the desk operator records without a model call (reproduction, goldens, owner,
        and preflight or bundle from operator evidence, always with ``engine: human``).

        Every ``evidence`` path must be an existing file inside the root; otherwise nothing is
        written. ``input_sha256`` hashes ``<path>\n<content>\n`` of each file, paths POSIX-relative
        to the root, sorted, without repeats (b1); empty without evidence. The verdict stays
        ``pending`` until ``deskops review dispose`` (r4).
        """
        operator = self._validate_record(kind, reason, operator)
        paths = self._resolve_evidence_paths(evidence)
        if not paths and kind != "owner":
            raise UsageError(f"--kind {kind} requires at least one --evidence")
        task_id, subject = self._record_subject(task_id, kind)
        input_sha256 = self._evidence_input_sha256(paths)
        actor = operator or self._identity()
        summary, title = self._record_summary_title(kind, task_id, operator, actor, paths)
        review_id, review_path = self._write_review(
            kind=kind,
            subject=subject,
            subject_ref="",
            engine="human",
            run_dir="",
            input_sha256=input_sha256,
            output_sha256="",
            verdict="pending",
            reason=reason,
            node_id=None,
            summary=summary,
            actor=actor,
            title=title,
        )
        return {
            "key": f"{task_id}/{kind}",
            "state": "recorded",
            "review_id": review_id,
            "review_path": review_path.relative_to(self.root).as_posix(),
            "evidence": paths,
            "input_sha256": input_sha256,
            "engine": "human",
            "operator": actor,
            "no_model_reason": NO_MODEL_REASON if kind in HUMAN_REVIEW_KINDS else "",
        }

    # ------------------------------------------------------------------ dispose
    def dispose(self, review_id: str, verdict: str, reason: str) -> dict[str, Any]:
        path = self._resolve_review_path(review_id)
        payload = doc_access.read_doc(path, ReviewDoc)
        if (payload.get("verdict") or "pending") != "pending":
            raise DomainError(
                f"Review '{review_id}' already has verdict '{payload.get('verdict')}'; only a pending review can be "
                f"disposed."
            )
        payload["verdict"] = verdict
        payload["reason"] = reason
        payload["disposed_at"] = _now()
        payload["disposed_by"] = self._identity()
        payload["disposition"] = f"Verdict {verdict}: {reason}"
        doc_access.write_doc(self.root, path, ReviewDoc, payload)
        return {
            "review_id": review_id,
            "verdict": verdict,
            "reason": reason,
            "disposed_at": payload["disposed_at"],
            "disposed_by": payload["disposed_by"],
        }

    def _resolve_review_path(self, review_id: str) -> Path:
        reviews_dir = self._reviews_dir()
        matches: list[Path] = []
        for path in sorted(reviews_dir.rglob("*.md")):
            try:
                payload = extract_payload(ReviewDoc, path.read_text(encoding="utf-8"))
            except Exception:
                continue
            if payload.get("id") == review_id:
                matches.append(path)
        if not matches:
            raise DomainError(f"Review '{review_id}' not found under {reviews_dir}")
        if len(matches) > 1:
            names = ", ".join(str(path.relative_to(self.desk_root)) for path in matches)
            raise DomainError(f"Ambiguous review selector '{review_id}': {names}")
        return matches[0]

    # ------------------------------------------------------------------ status
    def _review_records(self) -> list[dict[str, Any]]:
        records: list[dict[str, Any]] = []
        reviews_dir = self._reviews_dir()
        if not reviews_dir.exists():
            return records
        for path in sorted(reviews_dir.rglob("*.md")):
            try:
                records.append(extract_payload(ReviewDoc, path.read_text(encoding="utf-8")))
            except Exception:
                continue
        return records

    def _contract_sha(self, mode: str, task_path: Path, task_id: str) -> str:
        """SHA-256 of the review input with the TaskDoc text replaced by its ``__contract__``
        digest: what a preflight/bundle receipt's ``contract_sha256`` records and what the state
        compares, so the sldb header, tags, status, current_node, history and references of the
        task do not make a receipt stale. Empty when the task contract cannot be read."""
        digest = _task_contract_text(task_path.read_text(encoding="utf-8"), self._contract_sha256)
        if digest is None:
            return ""
        builder = self._preflight_input if mode == "preflight" else self._bundle_input
        input_data, _, _ = builder(task_path, task_id, task_text=digest)
        return _sha(input_data)

    @staticmethod
    def _record_is_current(record: dict[str, Any], contract_sha: str, current_sha: str) -> bool:
        recorded = str(record.get("contract_sha256") or "")
        if recorded:
            return bool(contract_sha) and recorded == contract_sha
        return record.get("input_sha256") == current_sha

    @staticmethod
    def _current_records_state(current: list[dict[str, Any]]) -> str:
        if not current:
            return "stale"
        verdicts = {record.get("verdict") for record in current}
        for verdict, state in (("accepted", "accepted"), ("rejected", "rejected"), ("pending", "reviewed")):
            if verdict in verdicts:
                return state
        has_technical = any(
            record.get("verdict") == "incomplete" and str(record.get("reason") or "") == "technical"
            for record in current
        )
        if "incomplete" in verdicts and not has_technical:
            return "incomplete"
        return "technical_failure"

    def _state_for_key(self, key: str, input_data: bytes, contract_sha: str = "") -> dict[str, Any]:
        """State of ``key`` over its receipts: a receipt with ``contract_sha256`` is current when
        that digest equals ``contract_sha``; an older receipt without it keeps the whole-input
        ``input_sha256`` comparison. The verdict priority among current receipts is unchanged."""
        current_sha = _sha(input_data)
        records = [record for record in self._review_records() if self._record_key(record) == key]
        if not records:
            state = "missing"
        else:
            current = [r for r in records if self._record_is_current(r, contract_sha, current_sha)]
            state = self._current_records_state(current)
        return {"key": key, "state": state, "input_sha256": current_sha}

    def _record_key(self, record: dict[str, Any]) -> str:
        subject = str(record.get("subject") or "")
        subject_ref = str(record.get("subject_ref") or "")
        kind = str(record.get("kind") or "")
        if subject:
            task_id = subject.split("@", 1)[0].rsplit(":", 1)[-1]
            return f"{task_id}/{kind}"
        if subject_ref:
            node_id = subject_ref.rsplit("#node:", 1)[-1]
            plan_path = subject_ref.split("#node:", 1)[0]
            plan_dir = Path(plan_path)
            if not plan_dir.is_absolute():
                plan_dir = self.root / plan_dir
            try:
                # Legítimo: mismo dag.yaml de trabajo del drawer (ver _load_dag).
                dag = yaml.safe_load((plan_dir / "dag.yaml").read_text(encoding="utf-8"))
                plan_id = dag["id"]
            except Exception:
                plan_id = plan_path.rsplit("/", 1)[-1]
            return f"{plan_id}/{node_id}"
        return f"unknown/{kind}"

    def status(self, target: str | None) -> list[dict[str, Any]]:
        if target:
            if self._is_plan_dir(target):
                return self._status_plan(target)
            return self._status_task(target)
        # No target: every key that has at least one ReviewDoc.
        keys: list[str] = []
        for record in self._review_records():
            key = self._record_key(record)
            if key not in keys and not key.startswith("unknown/"):
                keys.append(key)
        reports: list[dict[str, Any]] = []
        for key in keys:
            inputs = self._input_for_key(key)
            if inputs is None:
                reports.append({"key": key, "state": "missing", "input_sha256": ""})
            else:
                reports.append(self._state_for_key(key, *inputs))
        return reports

    def _is_plan_dir(self, target: str) -> bool:
        plan_dir = Path(target)
        if not plan_dir.is_absolute():
            plan_dir = self.root / plan_dir
        return (plan_dir / "dag.yaml").is_file()

    def _status_task(self, task_id: str) -> list[dict[str, Any]]:
        task_path, task_id = self._resolve_task(task_id)
        reports: list[dict[str, Any]] = []
        for mode, builder in (
            ("preflight", self._preflight_input),
            ("bundle", self._bundle_input),
        ):
            input_data, _, _ = builder(task_path, task_id)
            contract_sha = self._contract_sha(mode, task_path, task_id)
            reports.append(self._state_for_key(f"{task_id}/{mode}", input_data, contract_sha))
        return reports

    def _status_plan(self, plan_dir_str: str) -> list[dict[str, Any]]:
        plan_dir = Path(plan_dir_str)
        if not plan_dir.is_absolute():
            plan_dir = self.root / plan_dir
        dag, nodes = self._load_dag(plan_dir)
        reports: list[dict[str, Any]] = []
        for node_id in self._plan_nodes(dag):
            node = nodes[node_id]
            input_data, _, _ = self._node_input(plan_dir, dag, nodes, node)
            reports.append(self._state_for_key(f"{dag['id']}/{node_id}", input_data))
        return reports

    def _doc_input_for_key(self, doc_name: str) -> tuple[bytes, str] | None:
        """Current input of a ``doc`` receipt, rebuilt from the default store (a custom ``--store`` is not recorded)."""
        from sldb.api import indexed_documents

        store = doc_access.store_path(self.root)
        if not store.exists():
            return None
        hits = [d for d in indexed_documents(store) if d["name"] == doc_name]
        if len(hits) != 1:
            return None
        try:
            store, model, name, doc_path = self._resolve_store_doc(f"{hits[0]['model']}:{doc_name}", None)
            input_data, _, _ = self._doc_input(store, model, name, doc_path)
        except DomainError:
            return None
        return input_data, ""

    def _input_for_key(self, key: str) -> tuple[bytes, str] | None:
        """The current input of ``key`` and, for task keys, its contract digest (else empty)."""
        if "/preflight" in key or "/bundle" in key:
            task_id, _, mode = key.rpartition("/")
            if mode not in {"preflight", "bundle"}:
                return None
            try:
                task_path = self._task_path(task_id)
            except DomainError:
                return None
            builder = self._preflight_input if mode == "preflight" else self._bundle_input
            input_data, _, _ = builder(task_path, task_id)
            return input_data, self._contract_sha(mode, task_path, task_id)
        if key.endswith("/doc"):
            return self._doc_input_for_key(key[: -len("/doc")])
        # node key <plan-id>/<NODE>
        parts = key.split("/", 1)
        if len(parts) != 2:
            return None
        plan_id, node_id = parts
        plan_dir = self._find_plan_dir(plan_id)
        if plan_dir is None:
            return None
        dag, nodes = self._load_dag(plan_dir)
        node = nodes.get(node_id)
        if node is None:
            return None
        input_data, _, _ = self._node_input(plan_dir, dag, nodes, node)
        return input_data, ""

    # ------------------------------------------------------------------ public run
    def run_task(
        self,
        mode: str,
        task_id: str,
        *,
        run_name: str,
        engine: str,
        max_attempts: int,
        force: bool,
        reason: str,
        timeout: int,
    ) -> dict[str, Any]:
        if force and not (reason and reason.strip()):
            raise UsageError("--force requires --reason (recorded in manifest.json and the ReviewDoc)")
        task_path, task_id = self._resolve_task(task_id)
        model = self._task_model(task_path)
        subject = f"doc:{model}:{task_id}"
        builder = self._preflight_input if mode == "preflight" else self._bundle_input
        input_data, sources, omitted = builder(task_path, task_id)
        return self._run_one(
            contract_sha256=self._contract_sha(mode, task_path, task_id),
            run_name=run_name,
            key=f"{task_id}/{mode}",
            input_data=input_data,
            sources=sources,
            omitted=omitted,
            engine_id=engine,
            max_attempts=max_attempts,
            force=force,
            reason=reason,
            timeout=timeout,
            kind=mode,
            subject=subject,
            subject_ref="",
            node_id=None,
        )

    def run_doc(
        self,
        selector: str,
        *,
        store: str | Path | None = None,
        run_name: str,
        engine: str,
        max_attempts: int,
        force: bool,
        reason: str,
        timeout: int,
    ) -> dict[str, Any]:
        """Cold review of any store document (``<Modelo>:<nombre>``): composed text plus one-hop neighbours."""
        if force and not (reason and reason.strip()):
            raise UsageError("--force requires --reason (recorded in manifest.json and the ReviewDoc)")
        store_path, model, name, doc_path = self._resolve_store_doc(selector, store)
        input_data, sources, omitted = self._doc_input(store_path, model, name, doc_path)
        return self._run_one(
            run_name=run_name,
            key=f"{name}/doc",
            input_data=input_data,
            sources=sources,
            omitted=omitted,
            engine_id=engine,
            max_attempts=max_attempts,
            force=force,
            reason=reason,
            timeout=timeout,
            kind="doc",
            subject=f"doc:{model}:{name}",
            subject_ref="",
            node_id=None,
        )

    def run_nodes(
        self,
        plan_dir_str: str,
        ids: list[str],
        *,
        run_name: str,
        engine: str,
        max_attempts: int,
        force: bool,
        reason: str,
        timeout: int,
    ) -> list[dict[str, Any]]:
        if force and not (reason and reason.strip()):
            raise UsageError("--force requires --reason (recorded in manifest.json and the ReviewDoc)")
        plan_dir = Path(plan_dir_str)
        if not plan_dir.is_absolute():
            plan_dir = self.root / plan_dir
        dag, nodes = self._load_dag(plan_dir)
        plan_rel = plan_dir.relative_to(self.root).as_posix()
        selected = ids or self._plan_nodes(dag)
        reports: list[dict[str, Any]] = []
        for node_id in selected:
            if node_id not in nodes:
                raise DomainError(f"Unknown node '{node_id}' in {plan_dir / 'dag.yaml'}")
            node = nodes[node_id]
            input_data, sources, omitted = self._node_input(plan_dir, dag, nodes, node)
            reports.append(
                self._run_one(
                    run_name=run_name,
                    key=f"{dag['id']}/{node_id}",
                    input_data=input_data,
                    sources=sources,
                    omitted=omitted,
                    engine_id=engine,
                    max_attempts=max_attempts,
                    force=force,
                    reason=reason,
                    timeout=timeout,
                    kind="node",
                    subject="",
                    subject_ref=f"{plan_rel}/dag.yaml#node:{node_id}",
                    node_id=node_id,
                    plan_id=dag["id"],
                )
            )
        return reports
