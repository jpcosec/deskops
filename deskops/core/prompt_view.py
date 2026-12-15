"""La vista del prompt de una tarea: un solo texto, sin contradicciones.

Compone el encargo de un ejecutor o tester (la tarea y su contexto, lo que
``advance`` exige y las reglas de entrega de su rol) a partir del núcleo. Es la
única fuente de esas reglas de entrega: la usan ``dispatch start`` (que escribe
``prompt.md``), ``dispatch start --only-prompt`` (que solo lo escribe) y la
plantilla de scion (``agents.md``), para que ningún agente reciba dos textos
que se contradigan sobre si debe commitear.
"""

from __future__ import annotations

import shlex
from pathlib import Path
from typing import Any

__all__ = [
    "build_task_prompt",
    "delivery_instructions",
    "paseo_role_instructions",
    "quick_gates_instructions",
    "render_task_view",
    "role_instructions",
]


def quick_gates_instructions(role: str, quick_gates: list[str] | None, runtime: str = "scion") -> str:
    """Los gates rápidos que el desk declara, con cómo deben correr según el rol."""
    if not quick_gates:
        return ""
    command = shlex.join(quick_gates)
    python = "con el python del venv (/tmp/ws-venv en PATH)" if runtime == "scion" else "con el python del proyecto"
    if role == "executor":
        return (
            "\n## Gates rapidos del desk\n\n"
            f"Antes del commit corre, {python}:\n\n"
            f"    {command}\n\n"
            "Debe terminar con rc 0 antes de commitear; si falla, corrige y repite. "
            "Anota el comando y su rc en validation.log.\n"
        )
    return (
        "\n## Gates rapidos del desk\n\n"
        f"Antes del veredicto corre, {python}:\n\n"
        f"    {command}\n\n"
        "Si termina con rc distinto de 0 el veredicto es FALLA.\n"
    )


def worktree_instructions(worktree: Path | None, root: Path) -> str:
    """Dónde vive el código del agente cuando dispatch le dio un worktree propio."""
    if worktree is None:
        return ""
    return (
        "\n## Tu worktree\n\n"
        f"Tu codigo vive en un worktree propio, en la rama `deskops/{worktree.name}`:\n\n"
        f"    {worktree}\n\n"
        "Haz `cd` ahi: edita, corre los tests y commitea ahi (git add / git commit), no en el checkout "
        f"principal {root}. Las operaciones de desk (`deskops ... --root {root}`, evidencia en "
        "runs/subagents/..., `deskops advance task`) siguen usando el checkout principal. "
        "Al terminar, reap trae tus commits a la rama principal y borra el worktree.\n"
    )


def pytest_tmp_instructions(name: str, runtime: str = "scion") -> str:
    """El basetemp propio de pytest para que los temporales no pisen los de otros agentes."""
    where = (
        "en el /tmp del contenedor (muere con el agente) y no en el /dev/shm del host"
        if runtime == "scion"
        else "en un directorio propio de este agente, que reap borra"
    )
    return (
        "\n## Temporales de pytest\n\n"
        f"Antes de cualquier pytest exporta, para que sus temporales caigan {where}:\n\n"
        f'    export PYTEST_ADDOPTS="--basetemp=/tmp/pytest-{name}"\n'
    )


def delivery_instructions(role: str, task_id: str) -> str:
    """Las reglas de entrega del rol: cómo commitea el ejecutor y cómo prueba el tester.

    Es el único texto que dice si el agente commitea; ``agents.md`` de scion y
    ``prompt.md`` repiten exactamente esto.
    """
    if role == "executor":
        return (
            "## Entrega del ejecutor\n\n"
            "Al terminar, commitea solo los archivos que cambiaste para la tarea, nombrados uno por uno "
            "(los mismos que listas en result-summary.md):\n\n"
            "    git add <ruta> <ruta> ...\n"
            f'    git commit -m "<resumen>" -m "Task-Id: {task_id}"\n\n'
            "Nunca uses `git add -A`, `git add -u` sobre todo el arbol ni `git stash`: puede haber trabajo "
            "ajeno sin commitear. No hagas push. Recien despues ejecuta `deskops advance task`.\n"
        )
    if role == "tester":
        return (
            "## Como probar (tester)\n\n"
            "Ubica el trabajo del ejecutor:\n\n"
            f'    git log -1 --format=%H --grep "Task-Id: {task_id}"   # commit del ejecutor\n'
            "    git show --name-only <commit>                           # sus archivos\n\n"
            "Los tests a correr son los archivos tests/*.py de ese commit, mas tests/test_<modulo>.py "
            "cuando exista para cada modulo de codigo tocado; de a uno, con `TMPDIR=/tmp python -m pytest -q "
            "<archivo>`. "
            "No corras la suite completa: la corre integrate en el host.\n\n"
            "Escribe result-summary.md con el veredicto PASA o FALLA en la primera linea.\n\n"
            "Si el veredicto es PASA, toma `task_hands_to_closeout` antes de entregar: corre una vez\n"
            "`deskops advance task` desde `ritual-testing` (la tarea queda en `ritual-closeout`, lista para\n"
            "el cierre) y anotalo en result-summary.md. Si es FALLA, no avances la tarea. `closeout commit`\n"
            "evalua `task_completes` desde el nodo real y rechaza una tarea que no tomo esa arista.\n"
        )
    return ""


def role_instructions(
    role: str,
    task_id: str,
    quick_gates: list[str] | None = None,
    worktree: Path | None = None,
    root: Path | None = None,
    name: str = "",
    runtime: str = "scion",
) -> str:
    """Entrega del rol más entorno: temporales de pytest, gates rápidos y worktree."""
    return (
        delivery_instructions(role, task_id)
        + (pytest_tmp_instructions(name, runtime) if name else "")
        + quick_gates_instructions(role, quick_gates, runtime)
        + (worktree_instructions(worktree, root) if root is not None else "")
    )


def paseo_role_instructions(role: str, task_id: str, run_dir: str, root: Path, role_body: str) -> str:
    """Lo que un ``agents.md`` de scion dice, para paseo, que no tiene plantillas."""
    body = role_body.strip()
    lines = [
        "# Tu rol",
        "",
        f"Eres el {'ejecutor' if role == 'executor' else 'tester'} deskops de la tarea `{task_id}`, en el repo "
        f"`{root}`. "
        "El desk, no tu memoria, guarda el estado. Una sola tarea: no toques otras ni el board, ni cierres la tarea.",
        "Los CLI son `deskops` y `sldb` (aprendelos con `--help`); nunca edites a mano un documento del desk.",
    ]
    if body:
        lines += ["", body]
    lines += [
        "",
        "## Evidencia",
        "",
        f"Tu run_dir es `{run_dir}` (en `{root}`); no inventes otro. Deja ahi:",
        "",
        f"    deskops show board Board --root {root} > {run_dir}/board.txt",
        f"    deskops show task {task_id} --root {root} > {run_dir}/task.txt",
        f"    git -C {root} status --short --branch > {run_dir}/git-status.txt",
        "",
        "mas `validation.log` (el comando exacto y su codigo de salida) y `result-summary.md` (que hiciste, que "
        "corriste, que debe revisar el supervisor).",
        "",
        "## Al terminar",
        "",
        delivery_instructions(role, task_id).rstrip("\n"),
    ]
    if role == "executor":
        lines += [
            "",
            f"Con la evidencia escrita y el commit hecho, corre una vez `deskops advance task {task_id} --root "
            f"{root}`. "
            "Si queda bloqueado o un hook falla, anota el hallazgo en `result-summary.md`.",
            "Si terminas bloqueado o sin cambios, no avances la tarea: escribe el bloqueo en `result-summary.md`.",
        ]
    lines += [
        "",
        "Termina tu turno con una linea de resumen: deskops lee que terminaste cuando quedas inactivo y "
        "`result-summary.md` existe. No hagas push.",
    ]
    return "\n".join(lines) + "\n"


def render_task_view(task: Any, gates: list[dict[str, Any]]) -> str:
    """La tarea con su contexto (pills, átomos, archivos) y lo que ``advance`` exige de ella."""
    lines = [
        f"Task: {task.id}",
        f"Title: {task.title}",
        f"Status: {task.status}",
        f"Current node: {task.current_node}",
        f"Task type: {task.task_type}",
    ]
    lines.extend(_context_lines(task))
    lines.extend(_gate_lines(gates))
    return "\n".join(lines)


def _context_lines(task: Any) -> list[str]:
    lines: list[str] = []
    for label, values in (
        ("Inherits from", task.inherits_from),
        ("Pointers", task.pointers),
        ("References", task.effective_references or task.references),
        ("Pills", task.effective_pills or task.pills),
        ("Atoms", task.effective_atoms or task.atoms),
        ("Files", task.files),
        ("Depends on", task.depends_on),
    ):
        if values:
            lines.append(f"{label}:")
            lines.extend(f"- {item}" for item in values)
    return lines


def _gate_lines(gates: list[dict[str, Any]]) -> list[str]:
    if not gates:
        return []
    lines = ["Lifecycle gates (lo que advance exige):"]
    for gate in gates:
        lines.extend(_gate_line(gate))
    return lines


def _gate_line(gate: dict[str, Any]) -> list[str]:
    state = "open" if gate["holds"] else "closed"
    condition = gate["condition"] or "(none)"
    lines = [f"- {gate['relation_type']} -> {gate['target']}: {state} [{condition}]"]
    lines.extend(f"  post-hook {hook['name']}: {' '.join(hook['run'])}" for hook in gate.get("hooks") or [])
    lines.extend(f"  blocked by: {finding.get('message') or finding}" for finding in gate.get("findings") or [])
    return lines


def build_task_prompt(
    *,
    role: str,
    task_id: str,
    task_view: str = "",
    task_text: str = "",
    preamble: str = "",
    quick_gates: list[str] | None = None,
    worktree: Path | None = None,
    root: Path | None = None,
    name: str = "",
    runtime: str = "scion",
) -> str:
    """El prompt completo de una tarea para un rol: la única composición que existe.

    ``task_view`` es la tarea con su contexto y los gates de ``advance``;
    ``task_text`` es el documento de la tarea; ``preamble`` lleva el rol y la
    evidencia cuando el runtime no tiene plantilla (paseo). Detrás va la
    entrega del rol (``role_instructions``), sin texto duplicado propio.
    """
    parts = [part.rstrip("\n") for part in (preamble, task_view, task_text) if part.strip()]
    prompt = "\n\n".join(parts)
    prompt += role_instructions(role, task_id, quick_gates, worktree, root, name, runtime)
    if prompt and not prompt.endswith("\n"):
        prompt += "\n"
    return prompt
