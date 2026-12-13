"""Aceptación de átomos, mensajes, inbox y drawer: el efecto en el store y en los archivos."""

from __future__ import annotations

import json
from pathlib import Path

from conftest import Desk


def _add_atom(desk: Desk, title: str, *, conv: str | None = None, expect: int | None = 0) -> str:
    argv = [
        "add",
        "atom",
        "--title",
        title,
        "--five-wh-one-plus",
        "what",
        "--answer",
        f"Respuesta de aceptación para {title}.",
    ]
    if conv is not None:
        argv.extend(["--conv", conv])
    result = desk.run(*argv, expect=expect)
    if expect:
        return ""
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


# ------------------------------------------------- átomos: casos que la aceptación básica no cubría
def test_atoms_validate_all_reports_slug_and_provenance_errors(desk: Desk) -> None:
    (desk.root / "desk" / "atoms" / "atom-bad.md").write_text(
        "---\n"
        "id: bad-atom\n"
        "title: Bad Atom\n"
        "five_wh_one_plus: what\n"
        "tags:\n"
        "- unknown:value\n"
        "provenance: docs/missing-source.md\n"
        "---\n\n"
        "# Bad Atom\n\n"
        "## Answer\n\n"
        "Broken atom.\n",
        encoding="utf-8",
    )

    result = desk.run("atoms", "validate", "--all", expect=1)

    out = result.stdout + result.stderr
    assert "Atom: bad-atom" in out
    assert "filename must match atom id 'bad-atom'" in out
    assert "atom id must follow slug convention atom-<slug>" in out
    assert "provenance is not resolvable: docs/missing-source.md" in out


def _referencing_task(desk: Desk, atom_id: str) -> Path:
    task_path = desk.root / "desk" / "tasks" / "task-ref.md"
    task_path.write_text(f"# Ref\n\nReferences atom:{atom_id} from a task.\n", encoding="utf-8")
    return task_path


def test_atoms_delete_blocks_when_inbound_references_exist(desk: Desk) -> None:
    atom_id = _add_atom(desk, "Trackable atom")
    task_path = _referencing_task(desk, atom_id)

    result = desk.run("atoms", "delete", atom_id, expect=1)

    out = result.stdout + result.stderr
    assert f"Refusing to delete {atom_id}" in out
    assert "desk/tasks/task-ref.md:3" in out
    assert (desk.root / "desk" / "atoms" / f"{atom_id}.md").is_file()
    assert f"atom:{atom_id}" in task_path.read_text(encoding="utf-8")


def test_atoms_delete_force_removes_file_and_untracks_store_even_when_referenced(desk: Desk) -> None:
    atom_id = _add_atom(desk, "Trackable atom")
    task_path = _referencing_task(desk, atom_id)

    result = desk.run("atoms", "delete", atom_id, "--force")

    assert f"Deleted atom {atom_id}" in result.stdout
    assert "Store untracked: yes" in result.stdout
    assert not (desk.root / "desk" / "atoms" / f"{atom_id}.md").exists()
    assert f"atom:{atom_id}" in task_path.read_text(encoding="utf-8")
    assert [item for item in desk.sldb_find(atom_id) if item.get("doc") == atom_id] == []


def test_atoms_delete_with_reason_and_ref_records_the_retirement(desk: Desk) -> None:
    atom_id = _add_atom(desk, "Trackable atom")
    (desk.root / "replacement.md").write_text("# replacement\n", encoding="utf-8")

    refused = desk.run(
        "atoms", "delete", atom_id, "--reason", "Superseded by the replacement note", "--ref", "no-such-ref", expect=1
    )
    assert refused.returncode == 1
    assert (desk.root / "desk" / "atoms" / f"{atom_id}.md").is_file()

    result = desk.run(
        "atoms",
        "delete",
        atom_id,
        "--reason",
        "Superseded by the replacement note",
        "--ref",
        "replacement.md",
    )

    assert "Reason: Superseded by the replacement note" in result.stdout
    assert "Refs: replacement.md" in result.stdout
    assert not (desk.root / "desk" / "atoms" / f"{atom_id}.md").exists()
    entries = [
        json.loads(line) for line in (desk.root / "desk" / "retirements.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert entries == [
        {
            "path": f"desk/atoms/{atom_id}.md",
            "reason": "Superseded by the replacement note",
            "refs": ["replacement.md"],
        }
    ]


def test_add_atom_with_conv_writes_conversation_ref(desk: Desk) -> None:
    atom_id = _add_atom(desk, "Acuerdo uno", conv="#acuerdos-sldb1/1234")
    text = desk.text(f"desk/atoms/{atom_id}.md")
    assert "conversation_ref: '#acuerdos-sldb1/1234'" in text or "conversation_ref: #acuerdos-sldb1/1234" in text

    plain_id = _add_atom(desk, "Trackable atom")
    assert "conversation_ref" not in desk.text(f"desk/atoms/{plain_id}.md")


def test_list_atoms_filters_by_conv(desk: Desk) -> None:
    _add_atom(desk, "Uno", conv="#acuerdos-sldb1/1")
    _add_atom(desk, "Dos", conv="#acuerdos-sldb1")
    _add_atom(desk, "Tres", conv="#otro/9")
    _add_atom(desk, "Cuatro", conv="#acuerdos-sldb10/1")
    _add_atom(desk, "Trackable atom")

    result = desk.run("list", "atoms", "--conv", "#acuerdos-sldb1", "--format", "json")

    atoms = json.loads(result.stdout)["atoms"]
    assert sorted(a["id"] for a in atoms) == ["atom-dos", "atom-uno"]
    assert {a["conversation_ref"] for a in atoms} == {"#acuerdos-sldb1/1", "#acuerdos-sldb1"}


def test_add_atom_refuses_duplicate_conv(desk: Desk) -> None:
    first_id = _add_atom(desk, "Primero", conv="#h/5")

    result = desk.run(
        "add",
        "atom",
        "--title",
        "Segundo",
        "--five-wh-one-plus",
        "what",
        "--answer",
        "Respuesta de aceptación para Segundo.",
        "--conv",
        "#h/5",
        expect=1,
    )

    assert f"ya existe {first_id} con conversation_ref #h/5" in result.stderr
    assert not (desk.root / "desk" / "atoms" / "atom-segundo.md").exists()
