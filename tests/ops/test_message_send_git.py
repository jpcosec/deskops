"""`message send` entrega por git: commitea en un checkout al día y no escribe en uno atrás o sucio.

Dos repos git sintéticos (origen bare + clon destino) ejercitan la guarda del
checkout destino: atrasado respecto de su origin o sucio, el envío falla
nombrando el checkout y no deja la nota; al día y limpio, la nota y su track
quedan commiteados en el destino.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _git(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)
    assert result.returncode == 0, f"git {' '.join(args)}: {result.stderr or result.stdout}"
    return result


def _cli(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, "-m", "deskops", *args], cwd=cwd, capture_output=True, text=True)


def _send(sender: Path, target: Path, title: str) -> subprocess.CompletedProcess[str]:
    return _cli(
        sender,
        "message",
        "send",
        "Nota por git.",
        "--title",
        title,
        "--kind",
        "suggestion",
        "--root",
        str(target),
        "--format",
        "json",
    )


def _setup_target_with_origin(tmp_path: Path) -> tuple[Path, Path, Path]:
    """(sender, target, origin): target commiteado y pusheado a un origin bare, limpio.

    Devuelve también un segundo clon (`other`) para avanzar el origin por fuera
    del checkout destino y dejarlo atrás.
    """
    sender = tmp_path / "sender-repo"
    target = tmp_path / "target-repo"
    for repo in (sender, target):
        repo.mkdir(parents=True)
        init = _cli(repo, "init", str(repo))
        assert init.returncode == 0, init.stderr or init.stdout
    origin = tmp_path / "origin.git"
    subprocess.run(["git", "init", "-q", "--bare", str(origin)], check=True, capture_output=True)
    (target / "seed.txt").write_text("seed\n", encoding="utf-8")
    _git(target, "init", "-q", "-b", "main")
    _git(target, "config", "user.name", "Mensaje Test")
    _git(target, "config", "user.email", "mensaje@test.invalid")
    _git(target, "add", "-A")
    _git(target, "commit", "-q", "-m", "seed")
    _git(target, "remote", "add", "origin", str(origin))
    _git(target, "push", "-q", "-u", "origin", "main")
    assert _git(target, "status", "--porcelain").stdout == ""
    return sender, target, origin


def _advance_origin(tmp_path: Path, origin: Path) -> None:
    """Otro clon commitea y pushea: el checkout destino queda un commit atrás."""
    other = tmp_path / "other-clone"
    subprocess.run(["git", "clone", "-q", str(origin), str(other)], check=True, capture_output=True)
    _git(other, "config", "user.name", "Otro Test")
    _git(other, "config", "user.email", "otro@test.invalid")
    _git(other, "checkout", "-q", "-b", "main", "origin/main")
    (other / "seed.txt").write_text("avance fuera del checkout destino\n", encoding="utf-8")
    _git(other, "add", "seed.txt")
    _git(other, "commit", "-q", "-m", "avance remoto")
    _git(other, "push", "-q", "origin", "main")


def _notes(target: Path) -> list[Path]:
    inbox = target / "desk" / "inbox"
    return sorted(inbox.glob("*.md")) if inbox.exists() else []


def test_message_send_with_target_behind_origin_fails_and_writes_nothing(tmp_path: Path) -> None:
    sender, target, origin = _setup_target_with_origin(tmp_path)
    _advance_origin(tmp_path, origin)

    result = _send(sender, target, "Destino atrasado")

    assert result.returncode != 0, result.stdout + result.stderr
    output = result.stdout + result.stderr
    assert str(target.resolve()) in output
    message = json.loads(result.stdout)["error"]["message"]
    assert "atrás" in message and "origin/main" in message
    assert _notes(target) == []
    assert _git(target, "status", "--porcelain").stdout == ""


def test_message_send_with_a_dirty_store_commits_only_its_own_track(tmp_path: Path) -> None:
    sender, target, _origin = _setup_target_with_origin(tmp_path)
    store = target / ".sldb" / "store.yaml"
    store.write_text(
        store.read_text(encoding="utf-8").replace("policy: {}", "policy: {otra_sesion: true}"), encoding="utf-8"
    )

    result = _send(sender, target, "Store sucio")

    assert result.returncode == 0, result.stderr or result.stdout
    (note,) = _notes(target)
    committed_store = _git(target, "show", "HEAD:.sldb/store.yaml").stdout
    assert f"desk/inbox/{note.name}" in _git(target, "show", "--name-only", "--format=", "HEAD").stdout
    assert "otra_sesion" not in committed_store
    pending = _git(target, "diff", "HEAD", "--", ".sldb/store.yaml").stdout
    assert "+policy: {otra_sesion: true}" in pending and note.stem not in pending


def test_message_send_commits_only_the_note_when_other_files_are_dirty(tmp_path: Path) -> None:
    sender, target, _origin = _setup_target_with_origin(tmp_path)
    (target / "seed.txt").write_text("trabajo de otra sesión\n", encoding="utf-8")

    result = _send(sender, target, "Otro archivo sucio")

    assert result.returncode == 0, result.stderr or result.stdout
    (note,) = _notes(target)
    committed = _git(target, "show", "--name-only", "--format=", "HEAD").stdout.split()
    assert "seed.txt" not in committed and f"desk/inbox/{note.name}" in committed
    assert _git(target, "status", "--porcelain", "--", "seed.txt").stdout.strip().startswith("M")


def test_message_send_with_up_to_date_target_commits_note_and_track(tmp_path: Path) -> None:
    sender, target, _origin = _setup_target_with_origin(tmp_path)

    result = _send(sender, target, "Destino al dia")

    assert result.returncode == 0, result.stderr or result.stdout
    payload = json.loads(result.stdout)
    (note,) = _notes(target)
    head = _git(target, "rev-parse", "HEAD").stdout.strip()
    assert payload["commit"] == head
    assert _git(target, "status", "--porcelain").stdout == ""
    shown = _git(target, "show", f"HEAD:desk/inbox/{note.name}")
    assert "Destino al dia" in shown.stdout
    assert note.stem in _git(target, "log", "-1", "--format=%s").stdout


def test_message_send_to_a_fresh_repo_without_commits_writes_the_note(tmp_path: Path) -> None:
    """Un `git init` sin commits está en una rama sin nacer, no en HEAD detached: la nota se escribe."""
    sender = tmp_path / "sender-repo"
    target = tmp_path / "target-repo"
    for repo in (sender, target):
        repo.mkdir(parents=True)
        init = _cli(repo, "init", str(repo))
        assert init.returncode == 0, init.stderr or init.stdout
    _git(target, "init", "-q", "-b", "main")
    _git(target, "config", "user.name", "Mensaje Test")
    _git(target, "config", "user.email", "mensaje@test.invalid")

    result = _send(sender, target, "Repo recien iniciado")

    assert result.returncode == 0, result.stderr or result.stdout
    assert len(_notes(target)) == 1


def test_message_send_delivers_when_an_unrelated_inbox_note_is_deleted_uncommitted(tmp_path: Path) -> None:
    """Caso de la alerta de antonia-lab: una nota ajena borrada sin commitear no bloquea la entrega.

    La nota nueva se escribe y commitea sola, con su ruta explícita; la borrada
    queda como estaba (sin commitear) y no entra en el commit.
    """
    sender, target, _origin = _setup_target_with_origin(tmp_path)
    first = _send(sender, target, "Nota previa")
    assert first.returncode == 0, first.stderr or first.stdout
    (previous,) = _notes(target)
    previous.unlink()
    assert _git(target, "status", "--porcelain", "--", f"desk/inbox/{previous.name}").stdout.startswith(" D")

    result = _send(sender, target, "Entrega con nota ajena borrada")

    assert result.returncode == 0, result.stderr or result.stdout
    (note,) = _notes(target)
    assert note != previous
    committed = set(_git(target, "show", "--name-only", "--format=", "HEAD").stdout.split())
    assert f"desk/inbox/{note.name}" in committed
    assert f"desk/inbox/{previous.name}" not in committed
    assert committed <= {f"desk/inbox/{note.name}", ".sldb/store.yaml"}
    assert "Entrega con nota ajena borrada" in _git(target, "show", f"HEAD:desk/inbox/{note.name}").stdout
    status = _git(target, "status", "--porcelain").stdout
    assert f"D desk/inbox/{previous.name}" in status
