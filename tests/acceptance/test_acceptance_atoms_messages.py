"""Aceptación de átomos, mensajes, inbox y drawer: el efecto en el store y en los archivos."""

from __future__ import annotations

from pathlib import Path

from conftest import Desk


def _add_atom(desk: Desk, title: str) -> str:
    result = desk.run(
        "add",
        "atom",
        "--title",
        title,
        "--five-wh-one-plus",
        "what",
        "--answer",
        f"Respuesta de aceptación para {title}.",
    )
    return result.stdout.strip().splitlines()[0].split()[-1]


def _send_message(desk: Desk, title: str) -> Path:
    desk.run("message", "send", f"Cuerpo de {title}.", "--title", title)
    slug = title.lower().replace(" ", "-")
    matches = sorted((desk.root / "desk" / "inbox").glob(f"*{slug}.md"))
    assert len(matches) == 1, f"message send no dejó la nota {title} en el inbox"
    return matches[0]


# ------------------------------------------------------------------ átomos
def test_add_atom_creates_a_tracked_atom(desk: Desk) -> None:
    atom_id = _add_atom(desk, "Alpha atom")

    assert desk.find_doc(atom_id)["path"] == f"desk/atoms/{atom_id}.md"
    assert "Respuesta de aceptación para Alpha atom." in desk.text(f"desk/atoms/{atom_id}.md")


def test_atoms_validate_accepts_a_well_formed_atom(desk: Desk) -> None:
    atom_id = _add_atom(desk, "Valid atom")
    before = desk.text(f"desk/atoms/{atom_id}.md")

    result = desk.run("atoms", "validate", atom_id)

    assert "valid" in result.stdout
    assert desk.text(f"desk/atoms/{atom_id}.md") == before


def test_atoms_merge_keeps_the_source_as_a_redirect_stub(desk: Desk) -> None:
    source = _add_atom(desk, "Source atom")
    target = _add_atom(desk, "Target atom")

    desk.run("atoms", "merge", source, "--into", target)

    stub = desk.text(f"desk/atoms/{source}.md")
    assert f"merged into atom:{target}" in stub
    assert "Respuesta de aceptación para Target atom." in desk.text(f"desk/atoms/{target}.md")


def test_atoms_delete_removes_the_atom(desk: Desk) -> None:
    atom_id = _add_atom(desk, "Doomed atom")

    desk.run("atoms", "delete", atom_id)

    assert not (desk.root / "desk" / "atoms" / f"{atom_id}.md").exists()
    assert [item for item in desk.sldb_find(atom_id) if item.get("doc") == atom_id] == []


# ------------------------------------------------------------------ mensajes e inbox
def test_message_send_delivers_a_tracked_inbox_note(desk: Desk) -> None:
    note = _send_message(desk, "Hello title")

    assert note.parent == desk.root / "desk" / "inbox"
    assert "Cuerpo de Hello title." in note.read_text(encoding="utf-8")
    assert desk.find_doc(note.stem)["path"] == f"desk/inbox/{note.name}"


def test_message_list_shows_the_received_note(desk: Desk) -> None:
    note = _send_message(desk, "Listed title")

    result = desk.run("message", "list")

    assert note.stem in result.stdout
    assert "Listed title" in result.stdout


def test_message_ack_closes_the_note_with_its_reason(desk: Desk) -> None:
    note = _send_message(desk, "Ack title")

    desk.run("message", "ack", note.stem, "--reason", "visto en aceptación")

    text = note.read_text(encoding="utf-8")
    assert "status: closed" in text
    assert "ack_reason: visto en aceptación" in text


def test_promote_inbox_note_creates_a_drawer_candidate(desk: Desk) -> None:
    note = _send_message(desk, "Promote me")

    desk.run("promote", "inbox-to-drawer-task", note.stem)

    assert not note.exists()
    candidate = desk.root / "desk" / "drawer" / "tasks" / "task-promote-me.md"
    assert candidate.is_file()


# ------------------------------------------------------------------ drawer
def test_drawer_remove_deletes_the_entry(desk: Desk) -> None:
    note = _send_message(desk, "Remove me")
    desk.run("promote", "inbox-to-drawer-task", note.stem)
    candidate = desk.root / "desk" / "drawer" / "tasks" / "task-remove-me.md"
    assert candidate.is_file()

    desk.run("drawer", "remove", "task-remove-me")

    assert not candidate.exists()
