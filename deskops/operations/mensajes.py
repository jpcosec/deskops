"""R5 inbox messaging: notes sent, listed, read and acknowledged between repos."""

from __future__ import annotations

import os
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Any, Literal

from sldb.api import (
    SLDBStoreError,
    catalog_store,
    extract_payload,
    render_payload,
    store_links,
    store_project_root,
    transaction,
)

from ..models import InboxNoteDoc
from ._comun import (
    _config,
    _delete_doc,
    _ecosystem_registry_dir,
    _git,
    _has_store,
    _identity,
    _missing_repo_message,
    _record_retirement,
    _registry_entries,
    _rel,
    _sender_root,
    _slug,
    _split,
    _store,
    _store_tx,
    _validated,
    _write_file,
)
from .interface import OperationError, StaleVersion, _operation

WAKE_TIMEOUT = 60
_MEMINFO = Path("/proc/meminfo")
_PRESSURE = Path("/proc/pressure/memory")


def _catalog_desk(repo_id: str) -> Path | None:
    """The desk of the store this machine's catalog knows as ``repo_id`` (None when unknown)."""
    try:
        catalogued = catalog_store(repo_id)
    except Exception:
        return None
    return (store_project_root(catalogued) / "desk").resolve() if catalogued is not None else None


def _linked_desk(repo_id: str, root: Path) -> Path | None:
    """The desk of ``repo_id`` through the sender store's links (None when unlinked)."""
    if not _has_store(root):
        return None
    try:
        links = store_links(_store(root))
    except Exception:
        return None
    for link in links:
        if link.get("name") == repo_id and link.get("status") == "ok":
            return (store_project_root(Path(link["resolved"])) / "desk").resolve()
    return None


def _local_registered_desk(root: Path, repo_id: str) -> tuple[Path | None, list[dict[str, Any]]]:
    """(desk of ``repo_id`` in the local registry, all local entries); ([],) when unreadable."""
    try:
        local = _registry_entries(root / "desk", root)
    except SLDBStoreError:
        raise
    except Exception:
        return None, []
    for entry in local:
        if entry["id"] == repo_id and entry["root"] is not None and entry["root"].is_dir():
            return (entry["root"] / "desk").resolve(), local
    return None, local


def _ecosystem_registered_desk(root: Path, repo_id: str) -> tuple[Path | None, list[dict[str, Any]]]:
    """(desk of ``repo_id`` in the ecosystem registry, all ecosystem entries)."""
    eco_dir = _ecosystem_registry_dir()
    try:
        same = eco_dir.resolve() == (root / "desk" / "registry").resolve()
        ecosystem = [] if same else _registry_entries(eco_dir.parent, eco_dir.parent.parent)
    except Exception:
        return None, []
    for entry in ecosystem:
        if entry["id"] == repo_id and entry["root"] is not None and entry["root"].is_dir():
            return (entry["root"] / "desk").resolve(), ecosystem
    return None, ecosystem


def _find_registered_desk(repo_id: str, root: Path) -> Path:
    """The desk of a registered repo: local registry, machine catalog, ecosystem registry, store links."""
    found, local = _local_registered_desk(root, repo_id)
    if found is not None:
        return found
    if (found := _catalog_desk(repo_id)) is not None:
        return found
    found, ecosystem = _ecosystem_registered_desk(root, repo_id)
    if found is not None:
        return found
    if (found := _linked_desk(repo_id, root)) is not None:
        return found
    matches = [entry for entry in (*local, *ecosystem) if entry["id"] == repo_id]
    if not matches:
        raise SLDBStoreError(_missing_repo_message(repo_id, [*local, *ecosystem]))
    entry = matches[0]
    if entry["root"] is None:
        raise SLDBStoreError(f"Repository id '{repo_id}' has no registered root path.")
    if not entry["root"].is_dir():
        raise SLDBStoreError(
            f"Repository id '{repo_id}' is registered at '{entry['root']}', which does not exist "
            "on this machine. Fix its path in the registry (a '~/...' path resolves on every machine)."
        )
    return (entry["root"] / "desk").resolve()


def _message_desk(root: Path, repo: str) -> Path:
    """The desk messaging works on: a registered repo's, else the one at ``root``."""
    return _find_registered_desk(repo, root) if repo else root / "desk"


def _refuse_note(root: Path, reason: str) -> OperationError:
    return OperationError(f"message send: no se escribió la nota en el checkout destino {root}: {reason}")


def _git_top(root: Path) -> Path | None:
    """The git toplevel containing ``root``, or None when it is not a git checkout."""
    result = _git(root, "rev-parse", "--show-toplevel")
    if result.returncode != 0 or not result.stdout.strip():
        return None
    return Path(result.stdout.strip()).resolve()


def _upstream_ref(root: Path, branch: str) -> str | None:
    """The ref staleness is measured against: the branch upstream or ``origin/<branch>``."""
    upstream = _git(root, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{upstream}")
    if upstream.returncode == 0 and upstream.stdout.strip():
        return upstream.stdout.strip()
    origin_branch = f"origin/{branch}"
    check = _git(root, "rev-parse", "--verify", "--quiet", f"refs/remotes/{origin_branch}^{{commit}}")
    return origin_branch if check.returncode == 0 else None


def _verify_checkout(repo_root: Path) -> Path | None:
    """The git guard: a target with an origin must be on a branch, clean, identified and fresh."""
    root = repo_root.resolve()
    if _git_top(root) is None:
        return None
    branch = _git(root, "symbolic-ref", "--short", "-q", "HEAD").stdout.strip()
    if not branch:
        raise _refuse_note(root, "está en HEAD detached; commitear allí perdería la nota.")
    upstream = _upstream_ref(root, branch)
    if upstream is None:
        return None
    # store.yaml may be dirty from another session: the commit carries only this note's lines.
    status = _git(root, "status", "--porcelain", "-uno", "--", "desk/inbox")
    if status.returncode != 0:
        raise _refuse_note(root, f"no se pudo leer su estado git: {status.stderr.strip()}")
    if status.stdout.strip():
        first = status.stdout.strip().splitlines()[0]
        raise _refuse_note(
            root,
            f"tiene sin commitear lo que esta entrega toca (p. ej. '{first}'); "
            "commitea o descarta esos cambios antes de enviar.",
        )
    for key in ("user.name", "user.email"):
        if _git(root, "config", "--get", key).returncode != 0:
            raise _refuse_note(root, f"falta identidad git ({key}); configúrala antes de enviar.")
    remote = upstream.split("/", 1)[0]
    fetched = _git(root, "fetch", "-q", remote)
    if fetched.returncode != 0:
        detail = (fetched.stderr or fetched.stdout).strip()
        raise _refuse_note(root, f"no se pudo consultar su origin '{remote}' ({detail or 'fetch falló'})")
    behind = _git(root, "rev-list", "--count", f"HEAD..{upstream}")
    count = behind.stdout.strip() if behind.returncode == 0 else ""
    if count not in {"", "0"}:
        raise _refuse_note(root, f"está {count} commit(s) atrás de {upstream} (`git pull --ff-only` en ese checkout).")
    top = _git_top(root)
    assert top is not None
    return top


def _commit_note(top: Path, paths: list[Path], stem: str, target: str, store_before: str | None = None) -> str:
    """Commit the note and only its own store lines, with a private index; the new sha."""
    note, *rest = paths
    try:
        return _commit_only_note(
            top, note, rest[0] if rest else None, store_before, f"desk: nota {stem} para {target} [skip ci]", _git
        )
    except ValueError as exc:
        raise _refuse_note(top, str(exc)) from exc


def _store_with_only(top: Path, store: Path, before: str, git) -> str | None:
    """HEAD's store plus only what this delivery changed (``before`` -> worktree).

    Another session may have ``store.yaml`` modified without committing; a
    three-way merge carries this note's tracking and nothing of that session.
    """
    store_rel = os.path.relpath(store.resolve(), top)
    head = git(top, "show", f"HEAD:{store_rel}")
    if head.returncode != 0:
        return None
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        ours, base, theirs = (Path(tmp) / name for name in ("head", "before", "after"))
        ours.write_text(head.stdout, encoding="utf-8")
        base.write_text(before, encoding="utf-8")
        theirs.write_text(store.read_text(encoding="utf-8"), encoding="utf-8")
        merged = subprocess.run(
            ["git", "merge-file", "-p", str(ours), str(base), str(theirs)], capture_output=True, text=True, check=False
        )
    if merged.returncode != 0:
        raise ValueError("el store.yaml sin commitear choca con el seguimiento de la nota; commitéalo antes de enviar.")
    return merged.stdout


def _commit_only_note(top: Path, note: Path, store: Path | None, before: str | None, message: str, git) -> str:
    """Commit the note and its own store lines with a private index; the new sha.

    The checkout's index and the rest of a dirty ``store.yaml`` stay as they were,
    so another session's uncommitted work neither blocks the note nor leaks into it.
    """
    import tempfile

    old = git(top, "rev-parse", "HEAD").stdout.strip()
    with tempfile.TemporaryDirectory() as tmp:
        env = {**os.environ, "GIT_INDEX_FILE": str(Path(tmp) / "index"), "LC_ALL": "C"}

        def run(*argv: str, stdin: str | None = None) -> subprocess.CompletedProcess[str]:
            return subprocess.run(
                ["git", *argv], cwd=top, env=env, input=stdin, capture_output=True, text=True, check=False
            )

        run("read-tree", "HEAD")
        rels = [os.path.relpath(note.resolve(), top)]
        run("add", "--", rels[0])
        if store is not None and store.is_file():
            store_rel = os.path.relpath(store.resolve(), top)
            content = None if before is None else _store_with_only(top, store, before, git)
            if content is None:
                run("add", "--", store_rel)
            else:
                blob = run("hash-object", "-w", "--stdin", "--path", store_rel, stdin=content).stdout.strip()
                run("update-index", "--add", "--cacheinfo", f"100644,{blob},{store_rel}")
            rels.append(store_rel)
        tree = run("write-tree").stdout.strip()
        if tree == git(top, "rev-parse", "HEAD^{tree}").stdout.strip():
            raise ValueError("la nota no dejó cambios para commitear.")
        sha = run("commit-tree", tree, "-p", old, "-m", message).stdout.strip()
    if not sha or git(top, "update-ref", "-m", message, "HEAD", sha, old).returncode != 0:
        raise ValueError("no se pudo commitear la nota (HEAD cambió durante la entrega).")
    git(top, "reset", "-q", "--", *rels)
    return sha


def _memory_block(config: dict[str, Any]) -> str | None:
    """Why no job may start now (free memory / memory pressure), or None when one may."""
    available = None
    try:
        for line in _MEMINFO.read_text(encoding="utf-8").splitlines():
            if line.startswith("MemAvailable:"):
                available = int(line.split()[1]) / (1024 * 1024)
                break
    except (OSError, ValueError, IndexError):
        pass
    floor = config.get("queue_min_available_gb", 8)
    if available is not None and available < floor:
        return f"memoria disponible {available:.1f} GB < minimo {floor} GB"
    avg60 = None
    try:
        for line in _PRESSURE.read_text(encoding="utf-8").splitlines():
            if line.startswith("some "):
                for part in line.split()[1:]:
                    if part.startswith("avg60="):
                        avg60 = float(part.split("=", 1)[1])
    except (OSError, ValueError):
        pass
    ceiling = config.get("queue_max_psi_avg60", 10)
    if avg60 is not None and avg60 >= ceiling:
        return f"presion de memoria avg60 {avg60:.2f} >= maximo {ceiling:g}"
    return None


def _fill_markers(part: str, markers: dict[str, str]) -> str:
    for key, value in markers.items():
        part = part.replace("{" + key + "}", value)
    return part


def _wake_identity(root: Path, note: str) -> str | None:
    """Wake the desk identity for a delivered note when its config enables ``identity.wake``.

    Returns ``None`` when ``wake`` is not enabled, ``bloqueado: <reason>`` when free memory or
    memory pressure blocks a job, ``despertado`` when the configured command exits 0, and
    ``fallo: <reason>`` on timeout (``WAKE_TIMEOUT`` seconds), OS error or nonzero exit code.
    The command parts get ``{agent}``, ``{project}`` and ``{note}`` filled from the identity
    config and the note stem.
    """
    identity = _config(root).get("identity") or {}
    if not identity.get("wake"):
        return None
    if reason := _memory_block(_config(root)):
        return f"bloqueado: {reason}"
    markers = {"agent": identity.get("agent", ""), "project": identity.get("scion_project", ""), "note": note}
    argv = [_fill_markers(part, markers) for part in identity.get("command", [])]
    try:
        completed = subprocess.run(
            argv, stdin=subprocess.DEVNULL, capture_output=True, timeout=WAKE_TIMEOUT, check=False
        )
    except subprocess.TimeoutExpired:
        return "fallo: timeout"
    except OSError as exc:
        return f"fallo: {exc}"
    return "despertado" if completed.returncode == 0 else f"fallo: {completed.returncode}"


def _note_files(desk: Path) -> list[Path]:
    inbox = desk / "inbox"
    return sorted(inbox.glob("*.md"), reverse=True) if inbox.is_dir() else []


def _resolve_note(desk: Path, selector: str) -> Path:
    """One inbox note: exact filename/stem, else a unique case-insensitive fragment."""
    exact, fuzzy = _split(_note_files(desk), selector, fragment=True)
    if exact:
        return exact[0]
    if len(fuzzy) > 1:
        raise OperationError(
            f"Ambiguous message selector '{selector}' matches {len(fuzzy)} notes: "
            + ", ".join(path.stem for path in sorted(fuzzy))
            + ". Pass the full filename or stem."
        )
    if not fuzzy:
        raise OperationError(f"Unknown message: {selector}")
    return fuzzy[0]


def check_note_version(note: Path, version: str) -> None:
    """Refuse when the note's revision, as the inbox view gives it, is no longer ``version`` (empty: no check)."""
    if not version:
        return
    from .vistas import note_revision  # vistas imports this package at load time

    if note_revision(note) != version:
        raise StaleVersion(f"{note.stem} changed since it was read; read it again.", fix=f"message read {note.stem}")


def _note_payload(path: Path) -> tuple[dict[str, Any], str]:
    """The note through its model; a note the model cannot read still lists, with its raw text."""
    text = path.read_text(encoding="utf-8")
    try:
        return dict(extract_payload(InboxNoteDoc, text)), text
    except Exception:
        return {}, text


def _heading_title(text: str) -> str:
    for line in text.splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return ""


def _note_base(path: Path) -> tuple[dict[str, Any], str, str]:
    """(payload, raw text, title) of one inbox note."""
    payload, text = _note_payload(path)
    return payload, text, payload.get("title") or _heading_title(text) or path.stem


def _note_summary(path: Path) -> dict[str, Any]:
    payload, _, title = _note_base(path)
    return {
        "id": path.stem,
        "path": str(path),
        "kind": payload.get("kind") or "",
        "sender_project": payload.get("sender_project") or "",
        "target_project": payload.get("target_project") or "",
        "status": payload.get("status") or "",
        "created_at": payload.get("created_at") or "",
        "acknowledged_by": payload.get("acknowledged_by"),
        "acknowledged_at": payload.get("acknowledged_at"),
        "title": title,
    }


def _note_detail(path: Path) -> dict[str, Any]:
    payload, text, title = _note_base(path)
    detail: dict[str, Any] = {
        "id": path.stem,
        "path": str(path),
        "title": title,
        "body": payload.get("body") or (text.strip() if not payload else ""),
    }
    for key, value in payload.items():
        if key not in {"title", "body"} and value is not None:
            detail[key] = value
    detail["ack_reason"] = payload.get("ack_reason") or ""
    return detail


def _track_note(target_root: Path, rel: str, stem: str) -> str | None:
    """Track the note file at ``rel`` (None when the store refuses)."""
    try:
        with transaction(_store(target_root), pythonpath=str(target_root)) as tx:
            tx.track(rel, "InboxNoteDoc", stem)
    except Exception:
        return None
    return stem


@_operation(writes=True, cli=("message", "send"))
def message_send(
    body: str,
    *,
    title: str = "",
    kind: Literal["unclear", "suggestion", "alert"] = "suggestion",
    to: str = "",
    conv: str = "",
    root: str = ".",
) -> dict[str, Any]:
    """Send a message to a project desk: the note is written and committed in the target checkout.

    ``to`` names a registered repo (resolved through registries, catalog or store links);
    ``unowned`` maps to the sender config's ``unowned_target`` and raises ``OperationError``
    when unset. The target checkout, when a git repo with an upstream, must be on a branch,
    clean in ``desk/inbox``, have git identity configured and not be behind its upstream
    (refusals raise ``OperationError``). The note payload is validated as ``InboxNoteDoc``;
    ``conv``, when non-blank, is stored trimmed as ``conversation_ref`` (no format is
    enforced here). The note is created in the target store or written as a file, then the
    identity wake is attempted. Returns a dict with sender/target ids, path, tracked name,
    ``verified`` (tracked in the store), wake outcome and, when the target is a git checkout,
    the commit sha. Raises ``OperationError`` or store errors on refusal.
    """
    if not body.strip():
        raise OperationError("el cuerpo de la nota está vacío; escribe el mensaje")
    root_path = Path(root).resolve()
    if to == "unowned":
        to = str(_config(_sender_root()).get("unowned_target") or "")
        if not to:
            raise OperationError("unowned_target no configurado en desk/config.json ni en config.local.json")
    desk = _message_desk(root_path, to)
    target_root = desk.parent.resolve()
    target_project = _identity(target_root)
    top = _verify_checkout(target_root)
    store_file = target_root / ".sldb" / "store.yaml"
    store_before = store_file.read_text(encoding="utf-8") if store_file.is_file() else None
    inbox = desk / "inbox"
    inbox.mkdir(parents=True, exist_ok=True)
    now = datetime.now()
    note_title = title.strip() or (body.strip().splitlines()[0][:72] if body.strip() else "Message")
    stem = f"{now.strftime('%Y%m%d-%H%M%S')}-{kind}-{_slug(note_title)}"
    path = inbox / f"{stem}.md"
    payload: dict[str, Any] = {
        "kind": kind,
        "sender_project": _identity(_sender_root()),
        "target_project": target_project,
        "created_at": now.isoformat(timespec="seconds"),
        "status": "open",
        "title": note_title,
        "body": body.strip(),
    }
    if conv.strip():
        payload["conversation_ref"] = conv.strip()
    data = _validated(InboxNoteDoc, payload)
    tracked: str | None = None
    if not _has_store(target_root):
        _write_file(path, render_payload(InboxNoteDoc, data) + "\n")
    else:
        rel = _rel(target_root, path)
        try:
            with transaction(_store(target_root), pythonpath=str(target_root)) as tx:
                tx.create("InboxNoteDoc", stem, data, rel)
            tracked = stem
        except Exception:
            _write_file(path, render_payload(InboxNoteDoc, data) + "\n")
            tracked = _track_note(target_root, rel, stem)
    try:
        wake = _wake_identity(target_root, stem)
    except Exception as exc:
        wake = f"fallo: {exc}"
    result: dict[str, Any] = {
        "sender_project": data["sender_project"],
        "target_project": target_project,
        "path": str(path),
        "tracked_name": tracked,
        "verified": tracked is not None,
        "wake": wake,
    }
    if top is not None:
        store_yaml = target_root / ".sldb" / "store.yaml"
        others = [store_yaml] if store_yaml.is_file() else []
        result["commit"] = _commit_note(top, [path, *others], stem, target_project, store_before)
    return result


@_operation(cli=("message", "list"))
def message_list(*, repo: str = "", limit: int = 20, root: str = ".") -> dict[str, Any]:
    """List received messages, newest first."""
    desk = _message_desk(Path(root).resolve(), repo)
    return {"notes": [_note_summary(path) for path in _note_files(desk)[:limit]]}


@_operation(cli=("message", "read"))
def message_read(selector: str, *, repo: str = "", root: str = ".") -> dict[str, Any]:
    """Read one received message."""
    desk = _message_desk(Path(root).resolve(), repo)
    return _note_detail(_resolve_note(desk, selector))


@_operation(writes=True, cli=("message", "ack"))
def message_ack(
    selector: str, *, reason: str = "", repo: str = "", version: str = "", root: str = "."
) -> dict[str, Any]:
    """Acknowledge one received message, deleting its note and recording the reason.

    Resolves the note (unknown or ambiguous selectors raise ``OperationError``); ``version``,
    when given, is the sha256 of the bytes read and a changed note raises ``StaleVersion``.
    In the store transaction it records the retirement with the trimmed reason and
    deletes/untracks the note. Returns the deleted note id and path, target project,
    ``acknowledged_by``, timestamp, ``ack_reason`` and ``verified: True``.
    """
    root_path = Path(root).resolve()
    desk = _message_desk(root_path, repo)
    target_root = desk.parent.resolve()
    target_project = _identity(target_root)
    note = _resolve_note(desk, selector)
    check_note_version(note, version)
    payload, _ = _note_payload(note)
    acknowledged_at = datetime.now().isoformat(timespec="seconds")
    clean_reason = (reason or "").strip()
    rel = _rel(target_root, note)
    # The ack deletes the note and untracks it in the store's transaction, with its
    # retirements line in the same commit; a failure leaves the note as it was.
    with _store_tx(target_root):
        _record_retirement(target_root, rel, clean_reason, ())
        _delete_doc(target_root, note)
    return {
        "id": note.stem,
        "path": str(note),
        "status": "deleted",
        "target_project": payload.get("target_project") or target_project,
        "acknowledged_by": target_project,
        "acknowledged_at": acknowledged_at,
        "ack_reason": clean_reason,
        "verified": True,
    }
