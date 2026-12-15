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
import io
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import sldb.api as api

from deskops.operations import DeskopsOperations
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


_WRITE_TOOLS = {
    "deskops_advance",
    "deskops_closeout_commit",
    "deskops_review_dispose",
    "deskops_review_record",
    "deskops_message_send",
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
