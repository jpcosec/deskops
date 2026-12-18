"""Generated artifacts registered in the desk (``ArtifactDoc``) and the doctor check that finds
the ones nobody reads, that never ran, or whose file is gone (JP, decisions 6 and 7, 2026-11-19)."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sldb.api import add_model, indexed_documents, is_model_registered

from ..documents import address, create, read, update_field
from .interface import OperationError, _operation, _slug, _store

_FOLDER = "desk/artifacts"
_MODEL = "ArtifactDoc"


def _now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat()


def _clean(values: list[str] | None) -> list[str]:
    return [str(value).strip() for value in values or [] if str(value).strip()]


@_operation(writes=True, cli=("add", "artifact"))
def add_artifact(
    path: str,
    *,
    title: str,
    producer: str,
    consumer: list[str] | None = None,
    source: list[str] | None = None,
    session: str = "",
    regenerate: str = "",
    summary: str = "",
    ran: bool = False,
    root: str = ".",
) -> dict[str, Any]:
    """Register a generated artifact: its path, who produces it, from what and who reads it.

    ``ran`` stamps ``last_run`` with now (the artifact was just generated)."""
    if not path.strip() or not title.strip() or not producer.strip():
        raise OperationError("add artifact needs a path, a --title and a --producer")
    if not is_model_registered(_store(root), _MODEL):  # a desk made before ArtifactDoc
        add_model(_store(root), f"deskops.models:{_MODEL}", pythonpath=str(Path(root).resolve()))
    doc_id = f"artifact-{_slug(title)}"
    (Path(root).resolve() / _FOLDER).mkdir(parents=True, exist_ok=True)
    payload = {
        "id": doc_id,
        "title": title.strip(),
        "path": path.strip(),
        "producer": producer.strip(),
        "session": session.strip(),
        "sources": _clean(source),
        "consumers": _clean(consumer),
        "last_run": _now() if ran else "",
        "regenerate": regenerate.strip(),
        "summary": summary.strip(),
    }
    row = create(root, _MODEL, payload, path=f"{_FOLDER}/{doc_id}.md")
    return {**read(root, address(_MODEL, doc_id)), "path_doc": row["path"]}


@_operation(writes=True, cli=("artifact", "ran"))
def artifact_ran(artifact: str, *, root: str = ".") -> dict[str, Any]:
    """Stamp an artifact's ``last_run`` with now: it was generated again."""
    names = {row["name"] for row in indexed_documents(_store(root)) if row["model"] == _MODEL}
    name = artifact if artifact in names else f"artifact-{artifact}"
    if name not in names:
        raise OperationError(f"no artifact {artifact!r}", fix="ls desk/artifacts")
    update_field(root, address(_MODEL, name), "last_run", _now())
    return read(root, address(_MODEL, name))


def _file_exists(root: Path, path: str) -> bool:
    """A repo path here, or ``repo-<name>:<path>`` in a repo of this desk's registry."""
    from .closeout import _REPO_PATH, _registered_repo_root

    match = _REPO_PATH.fullmatch(path)
    if match:
        other = _registered_repo_root(root, match["repo"])
        return other is None or (Path(other) / match["path"]).exists()  # an unregistered repo is not judged
    return (root / path).exists()


def _artifact_check(root: Path) -> tuple[list[str], list[str], list[str]]:
    """An alert per registered artifact whose file is gone, that nobody reads, or that never ran."""
    alerts = []
    for row in indexed_documents(_store(str(root))):
        if row["model"] != _MODEL:
            continue
        artifact = read(str(root), address(_MODEL, row["name"]))
        problems = []
        if not _file_exists(root, str(artifact.get("path") or "")):
            problems.append(f"no existe {artifact.get('path')}")
        if not artifact.get("consumers"):
            problems.append("nadie lo lee (bórralo o declara consumers)")
        if not str(artifact.get("last_run") or "").strip():
            problems.append("nunca corrió (deskops artifact ran)")
        if problems:
            alerts.append(f"artefacto {row['name']}: " + "; ".join(problems))
    return [], sorted(alerts), []
