"""``deskops pr check``: the PR's document exists, validates and names real work (JP, 2026-11-19).

Runs in CI. A task closed by the PR is already deleted from desk/tasks, so a ``task-`` origin is
real when the file is there now or ever was in git's history.
"""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

from pydantic import ValidationError
from sldb.api import extract_payload

from ..models.pr import PRDoc
from .interface import OperationError, _operation

_TEXT_FIELDS = ("change", "testing", "pending")


def _task_ever_existed(root: Path, task_id: str) -> bool:
    if (root / "desk" / "tasks" / f"{task_id}.md").is_file():
        return True
    log = subprocess.run(
        ["git", "-C", str(root), "log", "--all", "--format=%H", "-1", "--", f"desk/tasks/{task_id}.md"],
        capture_output=True,
        text=True,
        check=False,
    )
    return bool(log.stdout.strip())


def _problems(root: Path, path: Path) -> list[str]:
    try:
        payload = extract_payload(PRDoc, path.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001 - any parse failure is a reason to refuse the PR
        return [f"{path.name} no se puede leer: {exc}"]
    try:
        doc = PRDoc.model_validate(payload)
    except ValidationError as exc:
        return [f"{path.name} no valida: {err['loc'][0] if err['loc'] else ''}: {err['msg']}" for err in exc.errors()]
    problems = [f"{path.name}: '{name}' está vacío" for name in _TEXT_FIELDS if not getattr(doc, name).strip()]
    problems += [
        f"{path.name}: origin nombra {item}, que no es ni fue una tarea de desk/tasks"
        for item in (entry.strip() for entry in doc.origin)
        if item.startswith("task-") and not _task_ever_existed(root, item)
    ]
    return problems


@_operation(cli=("pr", "check"))
def pr_check(pr: int, *, root: str = ".") -> dict[str, Any]:
    """Check ``desk/PRS/pr-<pr>.md``: it exists, validates as PRDoc, ``change``, ``testing`` and
    ``pending`` are not blank, and each ``task-`` origin is a task of desk/tasks now or in git's
    history. Raises ``OperationError`` (nonzero exit) listing every problem."""
    root_path = Path(root).resolve()
    path = root_path / "desk" / "PRS" / f"pr-{pr}.md"
    if not path.is_file():
        raise OperationError(f"el PR {pr} no trae su documento desk/PRS/pr-{pr}.md", fix=f"pr-{pr}.md en desk/PRS")
    problems = _problems(root_path, path)
    if problems:
        raise OperationError("; ".join(problems))
    return {"ok": True, "document": f"desk/PRS/pr-{pr}.md"}
