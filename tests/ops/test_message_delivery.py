"""Message delivery must not depend on the target desk registering the sender.

These are the three failures reported on 2026-10-18:

* a target without ``project_identity`` refused the note,
* a sender was resolved against the target's registry (so a repo that only
  registered itself made every foreign sender unresolvable),
* ``ack`` stopped finding the repo itself once its registry registered some
  other repo.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from sldb.runtime.validation import render_model_markdown

from deskops.core.models import InboxNoteDoc, RepositoryDoc

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _cli(root: Path, *argv: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, "-m", "deskops", *argv], cwd=root, capture_output=True, text=True)


def _init_repo(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    result = _cli(path, "init", str(path))
    assert result.returncode == 0, result.stderr or result.stdout
    return path


def _register(repo: Path, repo_id: str, repo_path: str) -> None:
    registry_dir = repo / "desk" / "registry"
    registry_dir.mkdir(parents=True, exist_ok=True)
    payload = {
        "id": repo_id,
        "name": repo_id,
        "path": repo_path,
        "status": "active",
        "description": f"Repository for {repo_id}.",
        "tags": [],
    }
    (registry_dir / f"repo-{repo_id}.md").write_text(
        render_model_markdown(RepositoryDoc, payload) + "\n", encoding="utf-8"
    )


def _store_snapshot(repo: Path) -> dict[str, bytes]:
    store = repo / ".sldb"
    return {
        path.relative_to(store).as_posix(): path.read_bytes() for path in sorted(store.rglob("*")) if path.is_file()
    }


def _write_note(repo: Path, stem: str, *, target_project: str) -> Path:
    inbox = repo / "desk" / "inbox"
    inbox.mkdir(parents=True, exist_ok=True)
    payload = {
        "kind": "suggestion",
        "sender_project": "sender-repo",
        "target_project": target_project,
        "created_at": "2026-01-01T00:00:00",
        "status": "open",
        "title": "Ack me",
        "body": "Please acknowledge this note.",
    }
    note = inbox / f"{stem}.md"
    note.write_text(render_model_markdown(InboxNoteDoc, payload) + "\n", encoding="utf-8")
    return note


def test_send_to_target_without_project_identity_uses_directory_name(tmp_path: Path) -> None:
    sender = _init_repo(tmp_path / "sender-repo")
    target = _init_repo(tmp_path / "TraderBot")
    (target / "desk" / "config.json").write_text("{}\n", encoding="utf-8")

    result = _cli(
        sender,
        "message",
        "send",
        "A note for an unconfigured desk.",
        "--title",
        "No identity",
        "--root",
        str(target),
        "--format",
        "json",
    )

    assert result.returncode == 0, result.stderr or result.stdout
    payload = json.loads(result.stdout)
    assert payload["sender_project"] == "sender-repo"
    assert payload["target_project"] == "TraderBot"
    assert "no project_identity" in result.stderr
    assert len(list((target / "desk" / "inbox").glob("*.md"))) == 1


def test_send_resolves_sender_from_sender_repo_not_target_registry(tmp_path: Path) -> None:
    sender = _init_repo(tmp_path / "sender-repo")
    target = _init_repo(tmp_path / "target-repo")
    # The target's local registry knows only itself, exactly like the reported case.
    _register(target, "target-repo", str(target))

    without_from = _cli(
        sender,
        "message",
        "send",
        "Sender comes from the sending repo.",
        "--title",
        "No sender override",
        "--root",
        str(target),
        "--format",
        "json",
    )
    with_from = _cli(
        sender,
        "message",
        "send",
        "Sender comes from the sending repo.",
        "--title",
        "Explicit sender",
        "--from",
        "sender-repo",
        "--root",
        str(target),
        "--format",
        "json",
    )

    assert without_from.returncode == 0, without_from.stderr or without_from.stdout
    assert with_from.returncode == 0, with_from.stderr or with_from.stdout
    assert json.loads(without_from.stdout)["sender_project"] == "sender-repo"
    assert json.loads(with_from.stdout)["sender_project"] == "sender-repo"
    assert json.loads(without_from.stdout)["target_project"] == "target-repo"


def test_send_with_root_tracks_only_in_target_store(tmp_path: Path) -> None:
    from sldb.api import doc_status

    sender = _init_repo(tmp_path / "repo-a")
    target = _init_repo(tmp_path / "repo-b")
    before = _store_snapshot(sender)

    result = _cli(
        sender,
        "message",
        "send",
        "A note addressed through --root.",
        "--title",
        "To a root",
        "--root",
        str(target),
        "--format",
        "json",
    )

    assert result.returncode == 0, result.stderr or result.stdout
    payload = json.loads(result.stdout)
    assert payload["verified"] is True
    assert _store_snapshot(sender) == before
    note = next((target / "desk" / "inbox").glob("*.md"))
    tracked = doc_status(target / ".sldb", note.stem)
    assert tracked.status == "ok"
    assert tracked.path == f"desk/inbox/{note.name}"
    assert not Path(tracked.path).is_absolute()
    assert doc_status(sender / ".sldb", note.stem).status == "missing"


def test_send_to_registered_repo_tracks_only_in_target_store(tmp_path: Path) -> None:
    from sldb.api import doc_status

    sender = _init_repo(tmp_path / "repo-a")
    target = _init_repo(tmp_path / "repo-b")
    _register(sender, "repo-b", str(target))
    before = _store_snapshot(sender)

    result = _cli(
        sender,
        "message",
        "send",
        "A note addressed through --to.",
        "--title",
        "To a registered repo",
        "--to",
        "repo-b",
        "--format",
        "json",
    )

    assert result.returncode == 0, result.stderr or result.stdout
    payload = json.loads(result.stdout)
    assert payload["verified"] is True
    assert _store_snapshot(sender) == before
    note = next((target / "desk" / "inbox").glob("*.md"))
    tracked = doc_status(target / ".sldb", note.stem)
    assert tracked.status == "ok"
    assert tracked.path == f"desk/inbox/{note.name}"
    assert not Path(tracked.path).is_absolute()
    assert doc_status(sender / ".sldb", note.stem).status == "missing"


def test_ack_falls_back_to_config_when_registry_lacks_itself(tmp_path: Path) -> None:
    repo = _init_repo(tmp_path / "graph-repo")
    # Registering somebody else used to hide the repo's own identity from ack.
    _register(repo, "graph_ui", str(tmp_path / "elsewhere"))
    note = _write_note(repo, "20260101-000000-suggestion-ackme", target_project="graph-repo")

    result = _cli(
        repo,
        "message",
        "ack",
        note.stem,
        "--root",
        str(repo),
        "--format",
        "json",
    )

    assert result.returncode == 0, result.stderr or result.stdout
    payload = json.loads(result.stdout)
    assert payload["status"] == "closed"
    assert payload["acknowledged_by"] == "graph-repo"
    assert payload["target_project"] == "graph-repo"


# --- identity wake ------------------------------------------------------------


def _set_local_config(repo: Path, data: dict) -> None:
    (repo / "desk" / "config.local.json").write_text(json.dumps(data), encoding="utf-8")


def _identity(log: Path, *, wake: bool = True) -> dict:
    # The memory gate off (0 GB / unreachable PSI ceiling): whether the wake runs must not
    # depend on the host running the suite (default minimum is 8 GB available).
    return {
        "queue_min_available_gb": 0,
        "queue_max_psi_avg60": 1e9,
        "identity": {
            "scion_project": "proj",
            "agent": "desk-id",
            "wake": wake,
            "command": ["sh", "-c", f'echo "$0 $1" >> {log}', "{agent}", "{note}"],
        },
    }


def _send(sender: Path, target: Path, *extra: str) -> subprocess.CompletedProcess[str]:
    return _cli(
        sender,
        "message",
        "send",
        "Hay trabajo.",
        "--title",
        "Trabajo",
        "--root",
        str(target),
        "--format",
        "json",
        *extra,
    )


def test_send_wakes_the_target_identity(tmp_path: Path) -> None:
    sender = _init_repo(tmp_path / "sender-repo")
    target = _init_repo(tmp_path / "target-repo")
    log = tmp_path / "wake.log"
    _set_local_config(target, _identity(log))

    result = _send(sender, target)

    assert result.returncode == 0, result.stderr or result.stdout
    note = next((target / "desk" / "inbox").glob("*.md"))
    assert log.read_text(encoding="utf-8").split() == ["desk-id", note.stem]


def test_send_does_not_wake_when_wake_is_false(tmp_path: Path) -> None:
    sender = _init_repo(tmp_path / "sender-repo")
    target = _init_repo(tmp_path / "target-repo")
    log = tmp_path / "wake.log"
    _set_local_config(target, _identity(log, wake=False))

    result = _send(sender, target)

    assert result.returncode == 0, result.stderr or result.stdout
    assert not log.exists()


def test_send_with_memory_gate_blocked_enqueues_wake_identity(tmp_path: Path, monkeypatch) -> None:
    from types import SimpleNamespace

    from deskops.runtime import queue
    from deskops.surfaces.cli.commands.message import MessageCLI

    sender = _init_repo(tmp_path / "sender-repo")
    target = _init_repo(tmp_path / "target-repo")
    log = tmp_path / "wake.log"
    config = _identity(log)
    config["queue_jobs"] = {"wake-identity": {"run": ["true"], "retry_exit_codes": [3]}}
    _set_local_config(target, config)
    monkeypatch.setattr(queue, "wait_reason", lambda _config: "memoria baja")
    monkeypatch.chdir(sender)
    args = SimpleNamespace(
        title="Trabajo",
        message="Hay trabajo.",
        kind="suggestion",
        root=str(target),
        desk_root=None,
        repo=None,
        store=None,
        pythonpath=None,
        sender="sender-repo",
        format="json",
    )

    assert MessageCLI()._deliver_note(args) == 0

    assert not log.exists()
    pending = list((target / "runs" / "queue" / "pending").glob("*wake-identity*.json"))
    assert len(pending) == 1


def test_wake_command_exits_3_when_blocked(tmp_path: Path) -> None:
    target = _init_repo(tmp_path / "target-repo")
    log = tmp_path / "wake.log"
    config = _identity(log)
    config["queue_min_available_gb"] = 10**9
    _set_local_config(target, config)

    result = _cli(target, "message", "wake", "--root", str(target), "--note", "n1")

    assert result.returncode == 3, result.stderr or result.stdout
    assert "bloqueado" in result.stdout
    assert not log.exists()
