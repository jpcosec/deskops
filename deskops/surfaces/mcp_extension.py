"""Extensión de deskops sobre el servidor MCP de sldb: las operaciones, una sola vez.

Cada herramienta delega en la única definición de la operación: la fachada
``deskops.operations.DeskopsOperations`` (show, list, next, advance, closeout verify y
commit, review, dispatch prompt). ``message`` y ``doctor`` reutilizan su handler CLI
existente (`surfaces.cli.commands.message` / `.doctor`), que sigue siendo su única
definición; esta superficie solo lo invoca y devuelve su salida como dato, sin copiar
su lógica. Bootstrap e init quedan fuera: corren antes de que exista un store.

El nivel es el del operador (`context.level`, el `--level` del servidor): las lecturas
se sirven en nivel 0 y las escrituras (advance, closeout commit, review dispose/record,
message send) se niegan por debajo del nivel 1, con la misma señal `unknown_tool` que
el servidor de sldb usa para una herramienta no servida en ese nivel.
"""

from __future__ import annotations

import contextlib
import datetime
import io
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import sldb.api as api

from deskops.operations import ARTIFACT_SUBJECTS, DEFAULT_ENGINE, DeskopsOperations
from deskops.surfaces.cli.commands.doctor import DoctorCLI
from deskops.surfaces.cli.commands.message import MessageCLI
from deskops.surfaces.cli.render import normalize


class _ToolContext:
    """Server + operator context plus the write-level guard every tool shares."""

    def __init__(self, server: Any, context: Any) -> None:
        self.server = server
        self.context = context

    def operations(self) -> DeskopsOperations:
        return DeskopsOperations(Path(self.context.project_root))

    def write_refusal(self, name: str) -> dict[str, Any] | None:
        if self.context.level >= 1:
            return None
        return {
            "found": False,
            "tool": name,
            "signal": {"class": "unknown_tool", "name": name},
            "explanation": (
                f"{name} needs write level 1; this server was started with level {self.context.level}. "
                "The level is set by the operator (`--level`), not by a tool argument."
            ),
        }

    @staticmethod
    def error(exc: Exception) -> dict[str, Any]:
        return {"ok": False, "exit_code": 1, "error": str(exc), "error_class": type(exc).__name__}

    def run_guarded(self, name: str, fn: Any) -> dict[str, Any]:
        refusal = self.write_refusal(name) if name in _WRITE_TOOLS else None
        if refusal is not None:
            return refusal
        try:
            return fn()
        except Exception as exc:  # noqa: BLE001 - el guard de sldb ya distingue; acá se nombra la causa
            return self.error(exc)


def register(server: Any, context: Any) -> None:
    """Publica las operaciones de deskops como herramientas del servidor de sldb."""
    tools = _ToolContext(server, context)
    _register_probe_tools(tools)
    _register_read_tools(tools)
    _register_write_tools(tools)
    _register_daily_read_tools(tools)
    _register_daily_write_tools(tools)


def _register_probe_tools(tools: _ToolContext) -> None:
    server = tools.server
    context = tools.context

    # ------------------------------------------------------------ sonda (se conserva)
    @server.tool()
    def deskops_probe_ping(message: str = "deskops") -> dict[str, Any]:
        """Devuelve `message` junto al nivel y el actor con los que arrancó el servidor."""
        return {"pong": message, "level": context.level, "actor": context.actor}

    @server.tool()
    def deskops_probe_models() -> dict[str, Any]:
        """Cuenta los modelos registrados en el store que sirve esta extensión."""
        models = [entry.name for entry in api.registered_models(context.store_path)]
        return {"models": models, "total": len(models)}


def _register_read_tools(tools: _ToolContext) -> None:
    server = tools.server
    context = tools.context
    operations = tools.operations
    run_guarded = tools.run_guarded

    # ------------------------------------------------------------ lecturas
    @server.tool()
    def deskops_show_task(task_id: str) -> dict[str, Any]:
        """Muestra una tarea y sus lifecycle gates, como `deskops show task`."""
        return run_guarded("deskops_show_task", lambda: _show_task(operations(), task_id))

    @server.tool()
    def deskops_list_tasks(host: str | None = None, tags: list[str] | None = None) -> dict[str, Any]:
        """Lista las tareas del Board, como `deskops list tasks` (filtros opcionales por host/tag)."""
        tasks = operations().list_tasks(host=host, tags=tags)
        return {
            "tasks": [
                {**normalize(task), "host": getattr(task, "host", None), "owner": getattr(task, "owner", None)}
                for task in tasks
            ]
        }

    @server.tool()
    def deskops_next(
        task_id: str | None = None, host: str | None = None, tags: list[str] | None = None
    ) -> dict[str, Any]:
        """El informe de siguiente acción (`deskops next`): fase, rito, pills y bloqueos."""
        return operations().next_action_report(task_id or None, host=host, tags=tags)

    @server.tool()
    def deskops_closeout_verify(task_id: str, run_dir: str | None = None) -> dict[str, Any]:
        """Verifica el closeout de una tarea sin escribir recibos (eso es el verify del CLI)."""
        return run_guarded(
            "deskops_closeout_verify", lambda: operations().verify_task_closeout(task_id, run_dir=run_dir)
        )

    @server.tool()
    def deskops_review_status(target: str | None = None) -> dict[str, Any]:
        """Los recibos de revisión y su estado, como `deskops review status`."""
        return {"reviews": operations().review_status(target)}

    @server.tool()
    def deskops_dispatch_prompt(role: str, task_id: str, runtime: str = "scion") -> dict[str, Any]:
        """El texto del prompt de una tarea para un rol: lo mismo que escribe `dispatch start`."""
        return run_guarded(
            "deskops_dispatch_prompt",
            lambda: {
                "role": role,
                "task_id": task_id,
                "prompt": operations().task_prompt(role, task_id, runtime=runtime),
            },
        )

    @server.tool()
    def deskops_message_list(limit: int = 20) -> dict[str, Any]:
        """Las notas del inbox del desk (las más nuevas primero), como `deskops message list`."""
        handler = MessageCLI()
        notes = handler._iter_notes(Path(context.project_root) / "desk")[:limit]
        return {"notes": [handler._note_summary(note) for note in notes]}

    @server.tool()
    def deskops_message_read(selector: str) -> dict[str, Any]:
        """Una nota del inbox por nombre o fragmento único, como `deskops message read`."""
        return run_guarded("deskops_message_read", lambda: _read_message(MessageCLI(), context.project_root, selector))

    @server.tool()
    def deskops_doctor() -> dict[str, Any]:
        """Corre `deskops doctor` sobre el desk servido y devuelve su salida y su código."""
        args = SimpleNamespace(root=str(context.project_root), repair=False)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            exit_code = DoctorCLI().run(args)
        return {"exit_code": exit_code, "healthy": exit_code == 0, "output": out.getvalue()}


def _register_write_tools(tools: _ToolContext) -> None:
    server = tools.server
    context = tools.context
    operations = tools.operations
    run_guarded = tools.run_guarded

    # ------------------------------------------------------------ escrituras (nivel >= 1)
    @server.tool()
    def deskops_advance(task_id: str, back_reason: str | None = None) -> dict[str, Any]:
        """Avanza el lifecycle de una tarea (o la devuelve con `back_reason`), como `deskops advance task`."""
        return run_guarded("deskops_advance", lambda: _advance(operations(), task_id, back_reason))

    @server.tool()
    def deskops_closeout_commit(
        task_id: str,
        run_dir: str | None = None,
        reason: str | None = None,
        paths: list[str] | None = None,
        message: str | None = None,
        run_id: str | None = None,
        session: str | None = None,
    ) -> dict[str, Any]:
        """El commit de cierre de una tarea: con `run_dir` enlazado o manual con `reason`."""
        return run_guarded(
            "deskops_closeout_commit",
            lambda: operations().closeout_commit(
                task_id, run_dir=run_dir, reason=reason, paths=paths, message=message, run_id=run_id, session=session
            ),
        )

    @server.tool()
    def deskops_review_dispose(review_id: str, verdict: str, reason: str) -> dict[str, Any]:
        """Dispone un recibo de revisión pendiente, como `deskops review dispose`."""
        return run_guarded("deskops_review_dispose", lambda: operations().review_dispose(review_id, verdict, reason))

    @server.tool()
    def deskops_review_record(
        task_id: str,
        kind: str,
        evidence: list[str] | None = None,
        reason: str = "",
        operator: str | None = None,
    ) -> dict[str, Any]:
        """Registra un recibo de revisión sin modelo, como `deskops review record`."""
        return run_guarded(
            "deskops_review_record",
            lambda: operations().review_record(task_id, kind, evidence, reason, operator),
        )

    @server.tool()
    def deskops_message_send(
        kind: str,
        body: str,
        title: str | None = None,
        repo: str | None = None,
        conversation_ref: str | None = None,
        sender: str | None = None,
    ) -> dict[str, Any]:
        """Envía una nota al inbox destino, como `deskops message send` (devuelve el recibo del envío)."""
        return run_guarded(
            "deskops_message_send",
            lambda: _send_message(context, kind, body, title, repo, conversation_ref, sender),
        )


_DAILY_ARTIFACT_SUBJECTS = {"pill", "ritual", "board", "atom", "inbox-note", "step"}


def _snake(name: str) -> str:
    return name.replace("-", "_")


def _register_daily_read_tools(tools: _ToolContext) -> None:
    server = tools.server
    context = tools.context
    operations = tools.operations
    run_guarded = tools.run_guarded

    def list_tool(artifact_id: str, plural: str):
        def tool() -> dict[str, Any]:
            return run_guarded(tool.__name__, lambda: {plural: operations().list_artifacts(artifact_id)})

        tool.__name__ = f"deskops_list_{_snake(plural)}"
        tool.__doc__ = f"Lista los {plural}, como `deskops list {plural}`."
        return tool

    def show_tool(artifact_id: str, subject: str):
        def tool(doc_id: str) -> dict[str, Any]:
            return run_guarded(tool.__name__, lambda: _show_artifact(operations(), artifact_id, doc_id, subject))

        tool.__name__ = f"deskops_show_{_snake(subject)}"
        tool.__doc__ = f"Muestra un {subject} por selector, como `deskops show {subject}`."
        return tool

    for artifact_id, meta in ARTIFACT_SUBJECTS.items():
        subject = str(meta["subject"])
        if subject == "atom":
            server.tool()(show_tool(artifact_id, subject))
        elif subject in _DAILY_ARTIFACT_SUBJECTS:
            server.tool()(list_tool(artifact_id, str(meta["list_subject"])))
            server.tool()(show_tool(artifact_id, subject))
    server.tool()(list_tool("artifact.review", "reviews"))
    server.tool()(show_tool("artifact.review", "review"))

    _register_atom_read_tools(tools)

    @server.tool()
    def deskops_graph_neighbors(node_id: str, graph: str | None = None) -> dict[str, Any]:
        """Vecinos entrantes/salientes de un nodo del grafo, como `deskops graph neighbors`."""
        return run_guarded("deskops_graph_neighbors", lambda: normalize(operations().graph_neighbors(node_id, graph)))

    @server.tool()
    def deskops_graph_missing(graph: str | None = None) -> dict[str, Any]:
        """Referencias del grafo que faltan, como `deskops graph missing`."""
        return run_guarded("deskops_graph_missing", lambda: _graph_missing(operations(), graph))

    @server.tool()
    def deskops_queue_list() -> dict[str, Any]:
        """Los jobs de la cola por estado, como `deskops queue list`."""
        return run_guarded("deskops_queue_list", lambda: operations().queue_list())

    @server.tool()
    def deskops_runs_list(task: str | None = None, host: str | None = None) -> dict[str, Any]:
        """El índice de runs del checkout, como `deskops runs list`."""
        return run_guarded("deskops_runs_list", lambda: _runs_list(operations(), task, host))

    @server.tool()
    def deskops_issue_list(status: str = "all") -> dict[str, Any]:
        """Las issues del desk, como `deskops issue list`."""
        return run_guarded("deskops_issue_list", lambda: {"issues": normalize(operations().issue_list(status))})

    @server.tool()
    def deskops_message_wake(note: str | None = None) -> dict[str, Any]:
        """Despierta la identidad del desk para una nota, como `deskops message wake`."""
        return run_guarded("deskops_message_wake", lambda: _wake_message(context, note))

    _register_view_tools(tools)


def _register_atom_read_tools(tools: _ToolContext) -> None:
    server = tools.server
    operations = tools.operations
    run_guarded = tools.run_guarded

    @server.tool()
    def deskops_list_atoms(
        axis_value: str | None = None,
        conv: str | None = None,
        atom_type: str | None = None,
        include_all: bool = False,
    ) -> dict[str, Any]:
        """Lista los átomos con filtros opcionales, como `deskops list atoms`."""
        return run_guarded(
            "deskops_list_atoms",
            lambda: _list_atoms(operations(), axis_value, conv, atom_type, include_all),
        )

    @server.tool()
    def deskops_atoms_validate(selector: str | None = None) -> dict[str, Any]:
        """Valida un átomo (o todos), como `deskops atoms validate`."""
        return run_guarded("deskops_atoms_validate", lambda: {"atoms": operations().validate_atoms(selector)})

    @server.tool()
    def deskops_atoms_citations(write: bool = False) -> dict[str, Any]:
        """Citas código→átomo: lista, huecas y huérfanos; con `write` las graba (nivel 1)."""
        if write:
            refusal = tools.write_refusal("deskops_atoms_citations")
            if refusal is not None:
                return refusal
        return run_guarded("deskops_atoms_citations", lambda: _citations(operations(), write))

    @server.tool()
    def deskops_atoms_tree() -> dict[str, Any]:
        """El árbol de dominio del desk, como `deskops atoms tree`."""
        return run_guarded("deskops_atoms_tree", lambda: operations().domain_tree().tree())


def _register_view_tools(tools: _ToolContext) -> None:
    from deskops.surfaces.cli.commands.view import board_view, drawer_view, inbox_view, task_view

    server = tools.server
    context = tools.context
    run_guarded = tools.run_guarded
    root = Path(context.project_root)

    @server.tool()
    def deskops_view_board() -> dict[str, Any]:
        """La vista Board (columnas del lifecycle con tarjetas), como `deskops view board`."""
        return run_guarded("deskops_view_board", lambda: board_view(root))

    @server.tool()
    def deskops_view_task(selector: str) -> dict[str, Any]:
        """La vista de una tarea, como `deskops view task`."""
        return run_guarded("deskops_view_task", lambda: task_view(root, selector))

    @server.tool()
    def deskops_view_drawer() -> dict[str, Any]:
        """La vista del drawer, como `deskops view drawer`."""
        return run_guarded("deskops_view_drawer", lambda: drawer_view(root))

    @server.tool()
    def deskops_view_inbox() -> dict[str, Any]:
        """La vista del inbox, como `deskops view inbox`."""
        return run_guarded("deskops_view_inbox", lambda: inbox_view(root))

    @server.tool()
    def deskops_view_agents(runs_limit: int = 20) -> dict[str, Any]:
        """Agentes vivos y últimos runs, como `deskops view agents`."""
        return run_guarded("deskops_view_agents", lambda: _agents_view(root, runs_limit))


def _register_daily_write_tools(tools: _ToolContext) -> None:
    server = tools.server
    context = tools.context
    operations = tools.operations
    run_guarded = tools.run_guarded

    def add_tool(artifact_id: str, subject: str):
        def tool(payload: dict[str, Any]) -> dict[str, Any]:
            return run_guarded(
                tool.__name__, lambda: _record_result(operations().create_artifact(artifact_id, payload))
            )

        tool.__name__ = f"deskops_add_{_snake(subject)}"
        tool.__doc__ = f"Crea un {subject} desde su payload, como `deskops add {subject}`."
        return tool

    def edit_tool(subject: str):
        def tool(selector: str, field: str, value: str) -> dict[str, Any]:
            return run_guarded(
                tool.__name__, lambda: _record_result(operations().edit_artifact_field(subject, selector, field, value))
            )

        tool.__name__ = f"deskops_edit_{_snake(subject)}"
        tool.__doc__ = f"Edita un campo de un {subject}, como `deskops edit {subject}`."
        return tool

    for artifact_id, meta in ARTIFACT_SUBJECTS.items():
        subject = str(meta["subject"])
        if subject in _DAILY_ARTIFACT_SUBJECTS and meta.get("create") is not False:
            server.tool()(add_tool(artifact_id, subject))
            server.tool()(edit_tool(subject))

    @server.tool()
    def deskops_add_task(payload: dict[str, Any]) -> dict[str, Any]:
        """Crea el bundle de una tarea desde su payload, como `deskops add task`."""
        return run_guarded("deskops_add_task", lambda: _record_result(operations().create_task_bundle(payload)))

    @server.tool()
    def deskops_edit_task(selector: str, field: str, value: str) -> dict[str, Any]:
        """Edita un campo de una tarea, como `deskops edit task`."""
        return run_guarded(
            "deskops_edit_task",
            lambda: _record_result(operations().edit_artifact_field("task", selector, field, value)),
        )

    @server.tool()
    def deskops_bind_pill(task: str, pill: str) -> dict[str, Any]:
        """Enlaza una pill a una tarea, como `deskops bind pill`."""
        return run_guarded("deskops_bind_pill", lambda: _bind_pill(operations(), task, pill))

    @server.tool()
    def deskops_message_ack(selector: str, reason: str = "") -> dict[str, Any]:
        """Reconoce una nota del inbox, como `deskops message ack`."""
        return run_guarded("deskops_message_ack", lambda: _ack_message(context, selector, reason))

    _register_task_flow_tools(tools)
    _register_review_run_tools(tools)
    _register_atom_write_tools(tools)
    _register_closeout_tools(tools)
    _register_drawer_tools(tools)


def _register_task_flow_tools(tools: _ToolContext) -> None:
    server = tools.server
    operations = tools.operations
    run_guarded = tools.run_guarded

    @server.tool()
    def deskops_queue_add(kind: str, task_id: str | None = None, transition: str | None = None) -> dict[str, Any]:
        """Encola un job, como `deskops queue add`."""
        return run_guarded("deskops_queue_add", lambda: {"job_id": operations().queue_add(kind, task_id, transition)})

    @server.tool()
    def deskops_dispatch_start(role: str, task_id: str, only_prompt: bool = False) -> dict[str, Any]:
        """Lanza (o solo escribe el prompt de) un agente, como `deskops dispatch start`."""
        return run_guarded(
            "deskops_dispatch_start",
            lambda: {
                "exit_code": operations().dispatch_start(role, task_id, only_prompt=only_prompt),
                "role": role,
                "task_id": task_id,
            },
        )

    @server.tool()
    def deskops_dispatch_reap(task_id: str) -> dict[str, Any]:
        """Para y borra los agentes terminados de una tarea, como `deskops dispatch reap`."""
        return run_guarded(
            "deskops_dispatch_reap", lambda: {"exit_code": operations().dispatch_reap(task_id), "task_id": task_id}
        )

    @server.tool()
    def deskops_runs_register(
        task_id: str,
        run_dir: str | None = None,
        run_id: str | None = None,
        mode: str = "external",
        host: str | None = None,
        outcome: str = "in_progress",
        started_at: str | None = None,
    ) -> dict[str, Any]:
        """Registra un run externo en el índice, como `deskops runs register`."""
        return run_guarded(
            "deskops_runs_register",
            lambda: {
                "run": operations().runs_register(
                    task_id,
                    run_dir=run_dir,
                    run_id=run_id,
                    mode=mode,
                    host=host,
                    outcome=outcome,
                    started_at=started_at,
                )
            },
        )

    @server.tool()
    def deskops_issue_close(selector: str, reason: str, ref: str | None = None, force: bool = False) -> dict[str, Any]:
        """Cierra una issue con su motivo, como `deskops issue close` (el archivo queda como traza)."""
        return run_guarded(
            "deskops_issue_close", lambda: normalize(operations().issue_close(selector, reason, ref, force=force))
        )

    @server.tool()
    def deskops_retire(path: str, reason: str, refs: list[str] | None = None, force: bool = False) -> dict[str, Any]:
        """Retira un documento obsoleto del desk, como `deskops retire`."""
        return run_guarded(
            "deskops_retire",
            lambda: normalize(operations().retire_document(path, reason, list(refs or []), force=force)),
        )

    @server.tool()
    def deskops_desk_replace(path: str, old: str, new: str, count: int = 1) -> dict[str, Any]:
        """Reemplaza texto exacto en un archivo del desk, como `deskops desk replace`."""
        return run_guarded(
            "deskops_desk_replace", lambda: normalize(operations().desk_replace(path, old, new, count=count))
        )


def _review_kwargs(
    run: str | None, engine: str | None, max_attempts: int, force: bool, reason: str, timeout: int
) -> dict[str, Any]:
    stamp = datetime.datetime.now(datetime.UTC).strftime("%Y%m%d-%H%M%S")
    return {
        "run_name": run or stamp,
        "engine": engine or DEFAULT_ENGINE,
        "max_attempts": max_attempts,
        "force": force,
        "reason": reason or "",
        "timeout": timeout,
    }


def _register_review_run_tools(tools: _ToolContext) -> None:
    server = tools.server
    operations = tools.operations
    run_guarded = tools.run_guarded

    @server.tool()
    def deskops_review_preflight(
        task_id: str,
        engine: str | None = None,
        max_attempts: int = 2,
        force: bool = False,
        reason: str = "",
        timeout: int = 900,
        run: str | None = None,
    ) -> dict[str, Any]:
        """Revisa una tarea en frío desde su TaskDoc, como `deskops review preflight`."""
        return run_guarded(
            "deskops_review_preflight",
            lambda: operations().review_run_task(
                "preflight", task_id, **_review_kwargs(run, engine, max_attempts, force, reason, timeout)
            ),
        )

    @server.tool()
    def deskops_review_bundle(
        task_id: str,
        engine: str | None = None,
        max_attempts: int = 2,
        force: bool = False,
        reason: str = "",
        timeout: int = 900,
        run: str | None = None,
    ) -> dict[str, Any]:
        """Revisa una tarea con su bundle frío completo, como `deskops review bundle`."""
        return run_guarded(
            "deskops_review_bundle",
            lambda: operations().review_run_task(
                "bundle", task_id, **_review_kwargs(run, engine, max_attempts, force, reason, timeout)
            ),
        )

    @server.tool()
    def deskops_review_doc(
        document: str,
        store: str | None = None,
        engine: str | None = None,
        max_attempts: int = 2,
        force: bool = False,
        reason: str = "",
        timeout: int = 900,
        run: str | None = None,
    ) -> dict[str, Any]:
        """Revisa en frío cualquier documento del store, como `deskops review doc`."""
        return run_guarded(
            "deskops_review_doc",
            lambda: operations().review_run_doc(
                document, store=store, **_review_kwargs(run, engine, max_attempts, force, reason, timeout)
            ),
        )

    @server.tool()
    def deskops_review_node(
        plan_dir: str,
        ids: list[str] | None = None,
        engine: str | None = None,
        max_attempts: int = 2,
        force: bool = False,
        reason: str = "",
        timeout: int = 900,
        run: str | None = None,
    ) -> dict[str, Any]:
        """Revisa los nodos de un dag.yaml del drawer, como `deskops review node`."""
        return run_guarded(
            "deskops_review_node",
            lambda: {
                "reviews": operations().review_run_nodes(
                    plan_dir, ids, **_review_kwargs(run, engine, max_attempts, force, reason, timeout)
                )
            },
        )


def _register_atom_write_tools(tools: _ToolContext) -> None:
    server = tools.server
    operations = tools.operations
    run_guarded = tools.run_guarded

    @server.tool()
    def deskops_atoms_create(
        doc_id: str,
        five_wh_one_plus: str,
        title: str | None = None,
        tags: list[str] | None = None,
        from_pill: str | None = None,
        from_graph: str | None = None,
        from_diagram: str | None = None,
        graph: str | None = None,
    ) -> dict[str, Any]:
        """Crea un átomo desde una fuente (pill/grafo/diagrama), como `deskops atoms create`."""
        return run_guarded(
            "deskops_atoms_create",
            lambda: normalize(
                operations().create_atom_from_source(
                    doc_id,
                    five_wh_one_plus=five_wh_one_plus,
                    title=title,
                    tags=list(tags or []),
                    from_pill=from_pill,
                    from_graph=from_graph,
                    from_diagram=from_diagram,
                    graph_path=graph,
                )
            ),
        )

    @server.tool()
    def deskops_atoms_delete(
        doc_id: str, force: bool = False, reason: str | None = None, refs: list[str] | None = None
    ) -> dict[str, Any]:
        """Borra un átomo tras chequear referencias, como `deskops atoms delete`."""
        return run_guarded(
            "deskops_atoms_delete",
            lambda: _record_result(operations().delete_atom(doc_id, force=force, reason=reason, refs=refs)),
        )

    @server.tool()
    def deskops_atoms_merge(doc_id: str, into: str, force: bool = False) -> dict[str, Any]:
        """Fusiona un átomo en otro reescribiendo referencias, como `deskops atoms merge`."""
        return run_guarded(
            "deskops_atoms_merge", lambda: normalize(operations().merge_atom(doc_id, into_selector=into, force=force))
        )

    @server.tool()
    def deskops_atoms_crossroad(path: str, title: str, content: str) -> dict[str, Any]:
        """Escribe el crossroad de un camino de dominio, como `deskops atoms crossroad`."""
        return run_guarded(
            "deskops_atoms_crossroad",
            lambda: _record_result(operations().domain_tree().create_crossroad(path, title=title, content=content)),
        )

    @server.tool()
    def deskops_atoms_proto(
        doc_id: str, title: str, content: str = "", tags: list[str] | None = None
    ) -> dict[str, Any]:
        """Crea un protoátomo libre, como `deskops atoms proto`."""
        return run_guarded(
            "deskops_atoms_proto",
            lambda: _record_result(
                operations().domain_tree().create_protoatom(doc_id, title=title, content=content, tags=list(tags or []))
            ),
        )

    @server.tool()
    def deskops_atoms_type_protoatom(
        doc_id: str,
        model: str,
        new_id: str | None = None,
        content_field: str | None = None,
        data: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Tipa un protoátomo a otro modelo, como `deskops atoms type`."""
        return run_guarded(
            "deskops_atoms_type_protoatom",
            lambda: normalize(
                operations()
                .domain_tree()
                .type_protoatom(doc_id, model_name=model, doc_id=new_id, content_field=content_field, data=data or {})
            ),
        )


def _register_closeout_tools(tools: _ToolContext) -> None:
    server = tools.server
    operations = tools.operations
    run_guarded = tools.run_guarded

    @server.tool()
    def deskops_closeout_supersede(
        task_id: str,
        reason: str = "",
        refs: list[str] | None = None,
        paths: list[str] | None = None,
        message: str | None = None,
    ) -> dict[str, Any]:
        """Cierra una tarea cuyo sujeto ya no existe, como `deskops closeout supersede`."""
        return run_guarded(
            "deskops_closeout_supersede",
            lambda: operations().closeout_supersede(task_id, reason=reason, refs=refs, paths=paths, message=message),
        )

    @server.tool()
    def deskops_closeout_defer(
        task_id: str,
        reason: str = "",
        refs: list[str] | None = None,
        paths: list[str] | None = None,
        message: str | None = None,
    ) -> dict[str, Any]:
        """Difiere una tarea al drawer en un commit, como `deskops closeout defer`."""
        return run_guarded(
            "deskops_closeout_defer",
            lambda: operations().closeout_defer(task_id, reason=reason, refs=refs, paths=paths, message=message),
        )

    @server.tool()
    def deskops_closeout_retire(task_id: str, reason: str = "", refs: list[str] | None = None) -> dict[str, Any]:
        """Retira una tarea ya resuelta antes del lifecycle, como `deskops closeout retire`."""
        return run_guarded(
            "deskops_closeout_retire", lambda: operations().closeout_retire(task_id, reason=reason, refs=refs)
        )

    @server.tool()
    def deskops_closeout_resolved_by(
        task_id: str,
        reason: str = "",
        refs: list[str] | None = None,
        tests: list[str] | None = None,
        paths: list[str] | None = None,
        message: str | None = None,
        validations: list[str] | None = None,
        authorized_by: str | None = None,
    ) -> dict[str, Any]:
        """Cierra una tarea cuyo trabajo ya está en el historial, como `deskops closeout resolved-by`."""
        return run_guarded(
            "deskops_closeout_resolved_by",
            lambda: operations().closeout_resolved_by(
                task_id,
                reason=reason,
                refs=refs,
                tests=tests,
                paths=paths,
                message=message,
                validations=validations,
                authorized_by=authorized_by,
            ),
        )


def _register_drawer_tools(tools: _ToolContext) -> None:
    from deskops.surfaces.cli.commands.promote import _parse_task_sections

    server = tools.server
    operations = tools.operations
    run_guarded = tools.run_guarded

    @server.tool()
    def deskops_promote_inbox_to_drawer_task(selector: str, title: str | None = None) -> dict[str, Any]:
        """Promueve una nota del inbox a candidata del drawer, como `deskops promote inbox-to-drawer-task`."""
        return run_guarded(
            "deskops_promote_inbox_to_drawer_task",
            lambda: normalize(operations().promote_inbox_to_drawer_task(selector, title, _parse_task_sections)),
        )

    @server.tool()
    def deskops_drawer_remove(
        selector: str, force: bool = False, reason: str | None = None, refs: list[str] | None = None
    ) -> dict[str, Any]:
        """Quita una entrada del drawer, como `deskops drawer remove`."""
        return run_guarded(
            "deskops_drawer_remove",
            lambda: normalize(operations().drawer_remove(selector, force=force, reason=reason, refs=refs)),
        )


_WRITE_TOOLS = {
    "deskops_add_atom",
    "deskops_add_board",
    "deskops_add_inbox_note",
    "deskops_add_pill",
    "deskops_add_ritual",
    "deskops_add_step",
    "deskops_add_task",
    "deskops_advance",
    "deskops_atoms_create",
    "deskops_atoms_crossroad",
    "deskops_atoms_delete",
    "deskops_atoms_merge",
    "deskops_atoms_proto",
    "deskops_atoms_type_protoatom",
    "deskops_bind_pill",
    "deskops_closeout_commit",
    "deskops_closeout_defer",
    "deskops_closeout_resolved_by",
    "deskops_closeout_retire",
    "deskops_closeout_supersede",
    "deskops_desk_replace",
    "deskops_dispatch_reap",
    "deskops_dispatch_start",
    "deskops_drawer_remove",
    "deskops_edit_atom",
    "deskops_edit_board",
    "deskops_edit_inbox_note",
    "deskops_edit_pill",
    "deskops_edit_ritual",
    "deskops_edit_step",
    "deskops_edit_task",
    "deskops_issue_close",
    "deskops_message_ack",
    "deskops_message_send",
    "deskops_promote_inbox_to_drawer_task",
    "deskops_queue_add",
    "deskops_retire",
    "deskops_review_bundle",
    "deskops_review_dispose",
    "deskops_review_doc",
    "deskops_review_node",
    "deskops_review_preflight",
    "deskops_review_record",
    "deskops_runs_register",
}


def _show_task(ops: DeskopsOperations, task_id: str) -> dict[str, Any]:
    task, gates = ops.show_task(task_id)
    if task is None:
        return {
            "found": False,
            "task_id": task_id,
            "signal": {"class": "unknown_document", "name": task_id},
            "explanation": f"no task {task_id!r}",
        }
    return {"found": True, "task": normalize(task), "lifecycle_gates": normalize(gates)}


def _advance(ops: DeskopsOperations, task_id: str, back_reason: str | None) -> dict[str, Any]:
    task, result = ops.advance_task(task_id, back_reason=back_reason or None)
    if task is None:
        return {
            "found": False,
            "task_id": task_id,
            "signal": {"class": "unknown_document", "name": task_id},
            "explanation": f"no task {task_id!r}",
        }
    return {"found": True, "task": normalize(task), "result": normalize(result)}


def _read_message(handler: MessageCLI, project_root: Any, selector: str) -> dict[str, Any]:
    note = handler._resolve_note(Path(project_root) / "desk", selector)
    if note is None:
        return {
            "found": False,
            "selector": selector,
            "signal": {"class": "unknown_document", "name": selector},
            "explanation": f"no message {selector!r}",
        }
    return {"found": True, **handler._note_detail(note)}


def _send_message(
    context: Any,
    kind: str,
    body: str,
    title: str | None,
    repo: str | None,
    conversation_ref: str | None,
    sender: str | None,
) -> dict[str, Any]:
    args = SimpleNamespace(
        message_command="send",
        root=str(context.project_root),
        repo=repo,
        store=str(context.store_path),
        pythonpath=None,
        format="json",
        kind=kind,
        body=body,
        message=body,
        title=title,
        conversation_ref=conversation_ref,
        sender=sender,
    )
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
        exit_code = MessageCLI().run(args)
    text = out.getvalue().strip()
    try:
        payload = json.loads(text) if text else {}
    except json.JSONDecodeError:
        return {"exit_code": exit_code, "output": text}
    return payload if isinstance(payload, dict) else {"exit_code": exit_code, "result": payload}


def _record_result(result: Any) -> dict[str, Any]:
    if hasattr(result, "task_id") and hasattr(result, "task_path"):
        return {"task_id": result.task_id, "task_path": str(result.task_path)}
    return {
        "kind": getattr(result, "kind", None),
        "doc_id": getattr(result, "doc_id", None),
        "path": str(getattr(result, "path", "")),
    }


def _show_artifact(ops: DeskopsOperations, artifact_id: str, doc_id: str, subject: str) -> dict[str, Any]:
    payload = ops.show_artifact(artifact_id, doc_id)
    if subject == "atom":
        cited_by = ops.atoms.cited_by(str(payload["id"]))
        if cited_by:
            payload = {**payload, "cited_by": cited_by}
    return payload


def _list_atoms(
    ops: DeskopsOperations, axis_value: Any, conv: Any, atom_type: Any, include_all: bool
) -> dict[str, Any]:
    axis, payloads = ops.list_atoms(axis_value, conv, atom_type, include_all)
    return {"axis": axis, "atoms": payloads}


def _citations(ops: DeskopsOperations, write: bool) -> dict[str, Any]:
    report = ops.atom_citations(write=write)
    return {
        "citations": normalize(report.citations),
        "broken": normalize(report.broken),
        "orphans": list(report.orphans),
        "created": list(report.created),
        "removed": list(report.removed),
        "written": report.written,
    }


def _graph_missing(ops: DeskopsOperations, graph: str | None) -> dict[str, Any]:
    findings = normalize(ops.graph_missing(graph))
    return {"findings": findings, "total": len(findings)}


def _runs_list(ops: DeskopsOperations, task: str | None, host: str | None) -> dict[str, Any]:
    runs = ops.runs_list(task_id=task, host=host)
    return {"runs": runs, "runs_total": len(runs)}


def _agents_view(root: Path, runs_limit: int) -> dict[str, Any]:
    from deskops.surfaces.view.desk_agents import agents_view

    return agents_view(root, runs_limit=runs_limit, herdr="herdr")


def _bind_pill(ops: DeskopsOperations, task: str, pill: str) -> dict[str, Any]:
    record, pill_id, changed = ops.bind_pill_to_task(task, pill)
    return {"record": _record_result(record), "pill_id": pill_id, "changed": changed}


def _run_message_cli(args: Any) -> dict[str, Any]:
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
        exit_code = MessageCLI().run(args)
    text = out.getvalue().strip()
    try:
        payload = json.loads(text) if text else {}
    except json.JSONDecodeError:
        return {"exit_code": exit_code, "output": text}
    if isinstance(payload, dict):
        return {"exit_code": exit_code, **payload}
    return {"exit_code": exit_code, "result": payload}


def _message_base_args(context: Any, command: str) -> SimpleNamespace:
    return SimpleNamespace(
        message_command=command,
        root=str(context.project_root),
        desk_root=None,
        repo=None,
        store=str(context.store_path),
        pythonpath=None,
        format="json",
    )


def _ack_message(context: Any, selector: str, reason: str) -> dict[str, Any]:
    args = _message_base_args(context, "ack")
    args.ack = selector
    args.selector = selector
    args.reason = reason
    return _run_message_cli(args)


def _wake_message(context: Any, note: str | None) -> dict[str, Any]:
    args = _message_base_args(context, "wake")
    args.note = note
    return _run_message_cli(args)
