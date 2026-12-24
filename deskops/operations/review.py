"""R4 review operations: preflight, bundle, node, doc, record, dispose, status."""

from __future__ import annotations

import hashlib
import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml
from sldb.api import document_contract_hash, frontmatter_mapping, transaction

from ..documents import address, create, model_type, read, resolve
from ..enrutado.catalogo import CatalogoNoDisponible
from ..enrutado.decision import Decision, SinCandidatos, config_de, decidir
from .interface import OperationError, StaleVersion, _operation, _store, _task_row

DEFAULT_ENGINE = "runtime-claude-haiku-reviewer"
# The default reviewer when a desk has no profile of that id: Claude Haiku, print mode, no tools.
_BUILTIN_PROFILES: dict[str, dict[str, Any]] = {
    DEFAULT_ENGINE: {
        "kind": "claude", "binary": "claude", "system_prompt_flag": "--system-prompt",
        "extra_args": ["--print", "--model", "haiku", "--tools", "", "--strict-mcp-config", "--setting-sources", ""],
    },
}
_PLACEHOLDER = "\u2e22"  # an unfilled template marker in a profile field
_MODEL_KINDS = ("preflight", "bundle", "reproduction", "goldens", "owner")


def _now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat()


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _model_class(root: str, row: dict[str, str]) -> Any:
    return model_type(root, row["model"])


def _contract_sha(root: str, row: dict[str, str]) -> str:
    path = Path(root).resolve() / row["path"]
    return document_contract_hash(_model_class(root, row), path.read_text(encoding="utf-8"))


def _review_number(review_dir: Path, prefix: str) -> int:
    if not review_dir.is_dir():
        return 1
    return len(list(review_dir.glob(f"{prefix}-*.md"))) + 1


def _engine_id(root: Path, engine: str) -> str:
    """The reviewer profile: ``engine``, else ``review_engine`` in desk/config.json, else Haiku."""
    from ._comun import _config  # _comun imports interface at load time

    return engine.strip() or str(_config(root).get("review_engine") or "").strip() or DEFAULT_ENGINE


def _profile(root: Path, engine_id: str) -> dict[str, Any]:
    """The RuntimeProfileDoc ``engine_id``: tracked, else its file in desk/runtimes/, else built in."""
    try:
        return read(root, address("RuntimeProfileDoc", engine_id))
    except LookupError:
        pass
    path = root / "desk" / "runtimes" / f"{engine_id}.md"
    if path.is_file():
        return frontmatter_mapping(path.read_text(encoding="utf-8")) or {}
    if engine_id in _BUILTIN_PROFILES:
        return _BUILTIN_PROFILES[engine_id]
    raise OperationError(
        f"no reviewer profile {engine_id!r} in desk/runtimes/",
        fix=f"review preflight <task> --engine {DEFAULT_ENGINE}",
    )


def _engine_argv(root: Path, engine_id: str) -> tuple[list[str], str]:
    """The reviewer command and the text to put ahead of its stdin (the system prompt when the
    profile has no flag for it), from the desk's RuntimeProfileDoc or the built-in default."""
    profile = _profile(root, engine_id)
    prompt = str(profile.get("system_prompt") or "").strip()
    if not prompt or prompt.startswith(_PLACEHOLDER):
        prompt = (Path(__file__).resolve().parents[1] / "data" / "reviewer_system_prompt.txt").read_text(
            encoding="utf-8"
        )
    binary = str(profile.get("binary") or profile.get("kind") or "")
    argv = [binary, *[str(arg) for arg in profile.get("extra_args") or []]]
    flag = str(profile.get("system_prompt_flag") or "").strip()
    return ([*argv, flag, prompt], "") if flag else (argv, prompt + "\n\n")


def _routes(root: Path, engine: str) -> bool:
    """Whether the reviewer model is routed: nobody chose an engine and ``routing.enabled`` is on."""
    from ._comun import _config  # _comun imports interface at load time

    chosen = engine.strip() or str(_config(root).get("review_engine") or "").strip()
    return not chosen and bool(config_de(root)["enabled"])


def _with_flag(argv: list[str], flag: str, value: str) -> list[str]:
    """``argv`` with the value after ``flag`` replaced, or both appended when the flag is absent."""
    if flag not in argv[:-1]:
        return [*argv, flag, value]
    at = argv.index(flag) + 1
    return [*argv[:at], value, *argv[at + 1 :]]


def _routed_argv(root: Path, decision: Decision) -> tuple[list[str], str]:
    """The reviewer command of ``routing.revisor_perfil`` with the decided provider and model."""
    argv, stdin_prefix = _engine_argv(root, config_de(root)["revisor_perfil"])
    argv = _with_flag(argv, "--provider", decision.provider)
    return _with_flag(argv, "--model", decision.model), stdin_prefix


def _run_pi(prompt: bytes, *, cwd: Path, argv: list[str], timeout: int = 600) -> tuple[str, str, int | None]:
    try:
        proc = subprocess.run(
            argv,
            input=prompt,
            cwd=str(cwd),
            capture_output=True,
            timeout=timeout,
        )
    except FileNotFoundError as exc:
        return "", str(exc), None
    except subprocess.TimeoutExpired as exc:
        return "", f"timeout after {timeout}s: {exc}", None
    stdout = proc.stdout.decode("utf-8", errors="replace") if isinstance(proc.stdout, bytes) else (proc.stdout or "")
    stderr = proc.stderr.decode("utf-8", errors="replace") if isinstance(proc.stderr, bytes) else (proc.stderr or "")
    return stdout, stderr, proc.returncode


def _write_attempt(
    root: Path,
    *,
    run_name: str,
    key: str,
    kind: str,
    input_data: bytes,
    sources: list[dict[str, Any]] | None = None,
    engine: str = DEFAULT_ENGINE,
    enrutar: bool = False,
) -> tuple[Path, str, str, str | None, str, int | None]:
    input_sha = _sha(input_data)
    base = root / "runs" / "subagents" / run_name / "context-review" / key / kind / input_sha
    attempt = 1
    while (base / f"attempt-{attempt}").exists():
        attempt += 1
    attempt_dir = base / f"attempt-{attempt}"
    attempt_dir.mkdir(parents=True, exist_ok=True)
    (attempt_dir / "input.md").write_bytes(input_data)
    decision, selection_reason = None, "default context reviewer"
    if enrutar:
        try:
            decision = decidir(root, "revisor", None)
        except (SinCandidatos, CatalogoNoDisponible) as exc:
            selection_reason = f"default context reviewer; no se enrutó: {exc}"
    if decision is None:
        argv, stdin_prefix = _engine_argv(root, engine)
    else:
        argv, stdin_prefix = _routed_argv(root, decision)
        engine, selection_reason = f"routed:{decision.provider}/{decision.model}", decision.motivo
        routing_text = json.dumps(decision.como_dict(), indent=2, ensure_ascii=False) + "\n"
        (attempt_dir / "routing.json").write_text(routing_text, encoding="utf-8")
    started = _now()
    stdout, stderr, returncode = _run_pi(stdin_prefix.encode() + input_data, cwd=root, argv=argv)
    finished = _now()
    (attempt_dir / "output.md").write_text(stdout, encoding="utf-8")
    (attempt_dir / "stderr.log").write_text(stderr, encoding="utf-8")
    technical_ok = returncode == 0 and "REFORMULACION" in stdout
    manifest = {
        "key": key,
        "kind": kind,
        "input_sha256": input_sha,
        "argv": [arg if len(arg) < 200 else "<system prompt>" for arg in argv],
        "binary": argv[0],
        "model": next((argv[i + 1] for i, arg in enumerate(argv[:-1]) if arg == "--model"), ""),
        "input_delivery": "stdin",
        "isolation_flags": [],
        "profile": engine,
        "selection_reason": selection_reason,
        "sources": sources or [],
        "omitted_sources": [],
        "started": started,
        "finished": finished,
    }
    manifest_text = json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"
    (attempt_dir / "manifest.json").write_text(manifest_text, encoding="utf-8")
    output_sha = _sha(stdout.encode())
    receipt = {
        "key": key,
        "technical_ok": technical_ok,
        "returncode": returncode,
        "input_sha256": input_sha,
        "output_sha256": output_sha,
        "start": started,
        "end": finished,
    }
    receipt_text = json.dumps(receipt, indent=2, ensure_ascii=False) + "\n"
    (attempt_dir / "receipt.json").write_text(receipt_text, encoding="utf-8")
    run_dir = attempt_dir.relative_to(root).as_posix()
    return attempt_dir, input_sha, output_sha, run_dir, stdout, returncode


def _create_receipt(
    root: Path,
    *,
    review_id: str,
    title: str,
    kind: str,
    subject: str,
    subject_ref: str,
    engine: str,
    actor: str,
    run_dir: str,
    input_sha: str,
    contract_sha: str,
    output_sha: str,
    verdict: str,
    reason: str,
    summary: str,
    path: Path,
) -> dict[str, str]:
    created = _now()
    payload: dict[str, Any] = {
        "id": review_id,
        "title": title,
        "kind": kind,
        "fact": "",
        "value": "",
        "subject": subject,
        "subject_ref": subject_ref,
        "engine": engine,
        "actor": actor or "deskops",
        "run_dir": run_dir,
        "input_sha256": input_sha,
        "contract_sha256": contract_sha,
        "output_sha256": output_sha,
        "verdict": verdict,
        "reason": reason,
        "created_at": created,
        "disposed_at": "",
        "disposed_by": "",
        "summary": summary,
        "disposition": "",
        "tags": [],
    }
    if verdict in {"accepted", "rejected"}:
        payload["disposed_at"] = created
        payload["disposed_by"] = actor or "deskops"
        payload["disposition"] = f"Verdict {verdict}: {reason}"
    path.parent.mkdir(parents=True, exist_ok=True)
    row = create(root, "ReviewDoc", payload, path=path.relative_to(root).as_posix())
    return {"review": review_id, "path": row["path"], "verdict": verdict}


def _task_review_input(task_md: str, task_id: str, kind: str) -> bytes:
    instruction = (
        f"Revisión en frío {kind} de la tarea {task_id}. Reformula el encargo, lista ambigüedades "
        "con cita textual y da el DRY-RUN sin ejecutar nada."
    )
    return (
        f"FILE:desk/tasks/{task_id}.md\n{task_md.rstrip()}\n\n"
        f"FILE:instruccion\n{instruction}\n"
    ).encode()


def _bundle_input(root: Path, row: dict[str, str], task_md: str, task_id: str) -> tuple[bytes, list[dict[str, Any]]]:
    parts = [f"FILE:desk/tasks/{task_id}.md\n{task_md.rstrip()}"]
    sources: list[dict[str, Any]] = [
        {"path": f"desk/tasks/{task_id}.md", "sha256": _sha(task_md.encode())}
    ]
    payload = read(root, address(row['model'], row['name']))
    board_path = root / "desk" / "tasks" / "Board.md"
    if board_path.is_file():
        board = frontmatter_mapping(board_path.read_text(encoding="utf-8")) or {}
        for ref in board.get("rituals") or []:
            p = root / str(ref)
            if p.is_file():
                text = p.read_text(encoding="utf-8", errors="replace")
                parts.append(f"FILE:{ref}\n{text.rstrip()}")
                sources.append({"path": str(ref), "sha256": _sha(text.encode())})
    for pill in payload.get("pills") or []:
        pill_path = root / "desk" / "contexts" / f"{pill}.md"
        if pill_path.is_file():
            text = pill_path.read_text(encoding="utf-8", errors="replace")
            rel = pill_path.relative_to(root).as_posix()
            parts.append(f"FILE:{rel}\n{text.rstrip()}")
            sources.append({"path": rel, "sha256": _sha(text.encode())})
    for ref in payload.get("files") or []:
        p = root / str(ref)
        if p.is_file() and p.stat().st_size < 60_000:
            text = p.read_text(encoding="utf-8", errors="replace")
            parts.append(f"FILE:{ref}\n{text.rstrip()}")
            sources.append({"path": str(ref), "sha256": _sha(text.encode())})
    instruction = (
        f"Cold-bundle de la tarea {task_id}: con el TaskDoc, los rituales del Board, las pills ligadas, "
        "los átomos ligados y los archivos que el TaskDoc nombra, reformula el encargo, lista "
        "ambigüedades con cita textual y da el DRY-RUN sin ejecutar nada."
    )
    parts.append(f"FILE:instruccion\n{instruction}")
    return ("\n\n".join(parts) + "\n").encode(), sources


def _run_review(
    root_path: Path,
    *,
    run_name: str,
    key: str,
    kind: str,
    title: str,
    summary: str,
    subject: str,
    subject_ref: str,
    input_data: bytes,
    sources: list[dict[str, Any]],
    contract_sha: str,
    engine: str = DEFAULT_ENGINE,
    enrutar: bool = False,
) -> tuple[dict[str, Any], str | None]:
    """One review assay: run the reviewer, then file its receipt; the run dir comes back too."""
    attempt_dir, input_sha, output_sha, run_dir, _stdout, _rc = _write_attempt(
        root_path,
        run_name=run_name,
        key=key,
        kind=kind,
        input_data=input_data,
        sources=sources,
        engine=engine,
        enrutar=enrutar,
    )
    # The receipt names the reviewer that ran, which routing may have changed.
    engine = json.loads((attempt_dir / "manifest.json").read_text(encoding="utf-8"))["profile"]
    technical_ok = run_dir is not None and _technical_ok(root_path, run_dir)
    review_dir = root_path / "desk" / "reviews" / key
    n = _review_number(review_dir, kind)
    result = _create_receipt(
        root_path,
        review_id=f"review-{key}-{kind}-{n}",
        title=title,
        kind=kind,
        subject=subject,
        subject_ref=subject_ref,
        engine=engine,
        actor="deskops",
        run_dir=run_dir or "",
        input_sha=input_sha,
        contract_sha=contract_sha,
        output_sha=output_sha,
        verdict="pending" if technical_ok else "incomplete",
        reason="" if technical_ok else "technical",
        summary=summary,
        path=review_dir / f"{kind}-{n}.md",
    )
    result["engine"] = engine
    return result, run_dir


def _review_task(root: str, task: str, kind: str, *, run: str = "", engine: str = "") -> dict[str, Any]:
    root_path = Path(root).resolve()
    engine_id = _engine_id(root_path, engine)
    row = _task_row(root, task)
    task_id = row["name"]
    task_md = (root_path / row["path"]).read_text(encoding="utf-8")
    if kind == "bundle":
        input_data, sources = _bundle_input(root_path, row, task_md, task_id)
    else:
        input_data, sources = _task_review_input(task_md, task_id, kind), []
    result, run_dir = _run_review(
        root_path,
        run_name=run.strip() or f"review-{task_id}",
        key=task_id,
        kind=kind,
        title=f"{kind.capitalize()} review of {task_id}",
        summary=f"{kind} review of {task_id}",
        subject="doc:" + address(row['model'], task_id),
        subject_ref="",
        input_data=input_data,
        sources=sources,
        contract_sha=document_contract_hash(_model_class(root, row), task_md),
        engine=engine_id,
        enrutar=_routes(root_path, engine),
    )
    result.update({"task": task_id, "run_dir": run_dir or "", "engine": result.pop("engine")})
    return result


def _technical_ok(root: Path, run_dir: str) -> bool:
    try:
        receipt = json.loads((root / run_dir / "receipt.json").read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return False
    return bool(receipt.get("technical_ok"))


@_operation(writes=True, cli=("review", "preflight"))
def review_preflight(task: str, *, run: str = "", engine: str = "", root: str = ".") -> dict[str, Any]:
    """Review a task from its TaskDoc alone (before dispatch).

    ``engine`` names a RuntimeProfileDoc in desk/runtimes/; empty uses ``review_engine`` from
    desk/config.json, else the model routed for the reviewer when ``routing.enabled`` is on
    (``route explain revisor``), else Claude Haiku (built in when the desk has no such profile).
    """
    return _review_task(root, task, "preflight", run=run, engine=engine)


@_operation(writes=True, cli=("review", "bundle"))
def review_bundle(task: str, *, run: str = "", engine: str = "", root: str = ".") -> dict[str, Any]:
    """Review a task with its full cold bundle (rituales, pills, átomos, files); ``engine`` as in preflight."""
    return _review_task(root, task, "bundle", run=run, engine=engine)


@_operation(writes=True, cli=("review", "record"))
def review_record(
    task: str,
    *,
    kind: str,
    operator: str = "",
    evidence: list[str] | None = None,
    reason: str = "",
    root: str = ".",
) -> dict[str, Any]:
    """Record a manual review receipt from operator evidence (no model call)."""
    if kind not in _MODEL_KINDS:
        raise OperationError(f"review record kind must be one of: {', '.join(_MODEL_KINDS)}")
    root_path = Path(root).resolve()
    row = _task_row(root, task)
    task_id = row["name"]
    task_md = (root_path / row["path"]).read_text(encoding="utf-8")
    review_dir = root_path / "desk" / "reviews" / task_id
    n = _review_number(review_dir, kind)
    review_id = f"review-{task_id}-{kind}-{n}"
    evidence_items = list(evidence or [])
    summary = f"manual {kind} review of {task_id}"
    if evidence_items:
        summary += "; evidence: " + ", ".join(evidence_items)
    result = _create_receipt(
        root_path,
        review_id=review_id,
        title=f"{kind.capitalize()} review of {task_id}",
        kind=kind,
        subject="doc:" + address(row['model'], task_id),
        subject_ref="",
        engine="human",
        actor=operator or "operator",
        run_dir="",
        input_sha=_sha(task_md.encode()),
        contract_sha=document_contract_hash(_model_class(root, row), task_md),
        output_sha="",
        verdict="pending",
        reason=reason,
        summary=summary,
        path=review_dir / f"{kind}-{n}.md",
    )
    result.update({"task": task_id, "engine": "human"})
    return result


@_operation(writes=True, cli=("review", "dispose"))
def review_dispose(
    review: str, *, verdict: str, reason: str = "", by: str = "", version: str = "", root: str = "."
) -> dict[str, Any]:
    """Write the verdict on one pending review receipt.

    ``by`` is who disposes (a person from the UI: it is recorded as ``disposed_by``; empty keeps
    the receipt's own actor). ``version`` is the receipt's ``revision`` (sha256 of its bytes) as
    the caller read it: if the receipt changed since, the verdict is refused (stale version).
    """
    if verdict not in {"accepted", "rejected", "incomplete"}:
        raise OperationError("verdict must be accepted, rejected, or incomplete")
    if verdict in {"accepted", "rejected"} and not reason.strip():
        raise OperationError(f"verdict {verdict!r} needs a non-empty --reason")
    try:
        row = resolve(root, review)
    except LookupError as exc:
        raise OperationError(str(exc)) from exc
    if row["model"] != "ReviewDoc":
        raise OperationError(f"{review!r} is a {row['model']}, not a review receipt")
    if version and _sha((Path(root).resolve() / row["path"]).read_bytes()) != version:
        raise StaleVersion(f"{row['name']} changed since it was read; read it again.", fix=f"show review {row['name']}")
    payload = read(root, address(row['model'], row['name']))
    if str(payload.get("verdict") or "pending") != "pending":
        raise OperationError(f"review {row['name']} already has verdict {payload.get('verdict')!r}")
    now = _now()
    actor = by.strip() or str(payload.get("actor") or "deskops")
    payload["verdict"] = verdict
    payload["reason"] = reason
    payload["disposed_at"] = now
    payload["disposed_by"] = actor
    payload["disposition"] = f"Verdict {verdict}: {reason or '(sin motivo)'}; disposed_by {actor}"
    with transaction(_store(root)) as tx:
        tx.update(row["path"], payload)
    return {"review": row["name"], "verdict": verdict, "disposed_by": actor, "disposed_at": now}


def _dag_nodes(dag: dict[str, Any]) -> tuple[dict[str, dict[str, Any]], list[str]]:
    """The dag's nodes by id and their review order (root first, then packages, then tasks)."""
    hierarchy = dag.get("hierarchy") or {}
    root = hierarchy.get("root")
    levels = [[root] if root else [], hierarchy.get("packages") or [], dag.get("tasks") or []]
    nodes = {str(item["id"]): item for level in reversed(levels) for item in level}
    order = list(dict.fromkeys(str(item["id"]) for level in levels for item in level))
    return nodes, order


def _review_dag_node(
    root_path: Path, *, run_name: str, plan_rel: str, plan_id: str, node_id: str, node: dict[str, Any]
) -> dict[str, Any]:
    """One dag node through the review assay."""
    contract = yaml.safe_dump(node, allow_unicode=True, sort_keys=False)
    subject_ref = f"{plan_rel}/dag.yaml#node:{node_id}"
    result, _run_dir = _run_review(
        root_path,
        run_name=run_name,
        key=f"{plan_id}-{node_id.lower()}",
        kind="node",
        title=f"Node review of {node_id}",
        summary=f"node review of {node_id}",
        subject="",
        subject_ref=subject_ref,
        input_data=(
            f"FILE:{subject_ref}\n{contract.rstrip()}\n\n"
            f"FILE:instruccion\nRevisa el nodo {node_id} y da REFORMULACION, AMBIGUEDADES, DRY-RUN y FUTURO.\n"
        ).encode(),
        sources=[{"path": subject_ref, "sha256": _sha(contract.encode())}],
        contract_sha="",
    )
    result.update({"node": node_id})
    return result


@_operation(writes=True, cli=("review", "node"))
def review_node(plan: str, *, run: str = "", root: str = ".") -> dict[str, Any]:
    """Review the nodes of a drawer dag.yaml (contract, neighbours, and gates)."""
    root_path = Path(root).resolve()
    plan_dir = Path(plan)
    if not plan_dir.is_absolute():
        plan_dir = root_path / plan_dir
    dag_path = plan_dir / "dag.yaml"
    if not dag_path.is_file():
        raise OperationError(f"No dag.yaml in plan directory {plan}")
    try:
        dag = yaml.safe_load(dag_path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as exc:
        raise OperationError(f"Could not parse {dag_path}: {exc}") from exc
    plan_id = str(dag.get("id") or plan_dir.name)
    nodes, order = _dag_nodes(dag)
    plan_rel = plan_dir.relative_to(root_path).as_posix() if plan_dir.is_relative_to(root_path) else str(plan_dir)
    run_name = run.strip() or f"review-{plan_id}"
    results = [
        _review_dag_node(
            root_path, run_name=run_name, plan_rel=plan_rel, plan_id=plan_id, node_id=node_id, node=nodes[node_id]
        )
        for node_id in order
    ]
    return {"plan": plan_id, "reviews": [item["review"] for item in results], "nodes": results}


@_operation(writes=True, cli=("review", "doc"))
def review_doc(selector: str, *, run: str = "", root: str = ".") -> dict[str, Any]:
    """Cold-review any store document (composed text plus its one-hop neighbours)."""
    root_path = Path(root).resolve()
    try:
        row = resolve(root, selector)
    except LookupError as exc:
        raise OperationError(str(exc)) from exc
    path = root_path / row["path"]
    markdown = path.read_text(encoding="utf-8")
    name = row["name"]
    result, _run_dir = _run_review(
        root_path,
        run_name=run.strip() or f"review-{name}",
        key=name,
        kind="doc",
        title=f"Document review of {name}",
        summary=f"document review of {name}",
        subject="doc:" + address(row['model'], name),
        subject_ref="",
        input_data=(
            f"FILE:{row['path']}\n{markdown.rstrip()}\n\n"
            f"FILE:instruccion\nRevisa el documento {name} y da REFORMULACION, AMBIGUEDADES, DRY-RUN y FUTURO.\n"
        ).encode(),
        sources=[{"path": row["path"], "sha256": _sha(markdown.encode())}],
        contract_sha="",
    )
    result.update({"document": name})
    return result


@_operation(cli=("review", "status"))
def review_status(task: str, *, root: str = ".") -> dict[str, Any]:
    """Compare current inputs with recorded review receipts without calling any model."""
    root_path = Path(root).resolve()
    row = _task_row(root, task)
    task_id = row["name"]
    current_contract = _contract_sha(root, row)
    reviews_dir = root_path / "desk" / "reviews" / task_id
    entries: list[dict[str, str]] = []
    if reviews_dir.is_dir():
        for path in sorted(reviews_dir.glob("*.md")):
            data = frontmatter_mapping(path.read_text(encoding="utf-8")) or {}
            kind = str(data.get("kind") or path.stem.split("-", 1)[0])
            receipt_contract = str(data.get("contract_sha256") or "")
            if kind in {"preflight", "bundle"} and receipt_contract:
                state = "current" if receipt_contract == current_contract else "stale"
            else:
                state = "current"
            entries.append(
                {
                    "review": f"{task_id}/{kind}",
                    "id": str(data.get("id") or path.stem),
                    "state": state,
                    "verdict": str(data.get("verdict") or ""),
                }
            )
    stale = [entry for entry in entries if entry["state"] == "stale"]
    return {"task": task_id, "contract_sha256": current_contract, "stale": len(stale), "reviews": entries}
