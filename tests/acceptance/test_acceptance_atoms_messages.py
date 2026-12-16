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


def test_message_ack_deletes_the_note_and_records_its_reason(desk: Desk) -> None:
    note = _send_message(desk, "Ack title")

    desk.run("message", "ack", note.stem, "--reason", "visto en aceptación")

    assert not note.exists()
    relative = f"desk/inbox/{note.name}"
    assert f" D {relative}" in desk.git("status", "--porcelain").splitlines() or not desk.git(
        "ls-files", "--", relative
    )
    retirements = desk.text("desk/retirements.jsonl")
    assert relative in retirements and "visto en aceptación" in retirements
    assert note.stem not in desk.run("message", "list").stdout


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


def test_atoms_validate_all_skips_a_repos_own_documents_under_desk_atoms(desk: Desk) -> None:
    # tutor_apoe 2026-12-15: its taxonomy nodes live in desk/atoms/branches/branch-*.md with
    # their own model; only atom-*.md files are atoms.
    branches = desk.root / "desk" / "atoms" / "branches"
    branches.mkdir(parents=True)
    (branches / "branch-uno.md").write_text(
        "---\nid: branch-uno\nnode_type: branch\nparent_id: root\n---\n\n# Rama uno\n", encoding="utf-8"
    )
    atom_id = _add_atom(desk, "Valid atom next to branches")

    result = desk.run("atoms", "validate", "--all")

    out = result.stdout + result.stderr
    assert "branch-uno" not in out
    assert atom_id in out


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


# ------------------------------------------------- merge de átomos: casos que el stub de aceptación no cubría
_SOURCE_ATOM = """---
id: atom-source-guidance
title: Source Guidance
five_wh_one_plus: how
tags:
- system:deskops
- topic:merge
- topic:source
provenance: docs/source-guidance.md
---

# Source Guidance

## Answer

Prefer explicit redirects during knowledge refactors.
"""
_TARGET_ATOM = """---
id: atom-target-guidance
title: Target Guidance
five_wh_one_plus: how
tags:
- system:deskops
- topic:merge
- topic:target
provenance: docs/target-guidance.md
---

# Target Guidance

## Answer

Keep canonical guidance on the surviving atom.
"""
_MISMATCHED_TARGET_ATOM = (
    _TARGET_ATOM.replace("five_wh_one_plus: how", "five_wh_one_plus: why")
    .replace("- topic:target\n", "")
    .replace("Keep canonical guidance on the surviving atom.", "Why this guidance exists matters.")
)
_DEDUPE_TARGET_ATOM = _TARGET_ATOM + "\nPrefer explicit redirects during knowledge refactors.\n"


def _write_merge_atoms(desk: Desk, *, target_text: str = _TARGET_ATOM) -> tuple[Path, Path]:
    # Los átomos nacen trackeados (add atom); el contenido se reemplaza por las plantillas
    # del caso, con el mismo id/título que el alta generó.
    assert _add_atom(desk, "Source Guidance") == "atom-source-guidance"
    assert _add_atom(desk, "Target Guidance") == "atom-target-guidance"
    docs = desk.root / "docs"
    docs.mkdir(parents=True, exist_ok=True)
    (docs / "source-guidance.md").write_text("Source guidance.\n", encoding="utf-8")
    (docs / "target-guidance.md").write_text("Target guidance.\n", encoding="utf-8")
    source_path = desk.root / "desk" / "atoms" / "atom-source-guidance.md"
    target_path = desk.root / "desk" / "atoms" / "atom-target-guidance.md"
    source_path.write_text(_SOURCE_ATOM, encoding="utf-8")
    target_path.write_text(target_text, encoding="utf-8")
    return source_path, target_path


def _merge(desk: Desk, *extra: str, expect: int | None = 0):
    return desk.run("atoms", "merge", "atom-source-guidance", "--into", "atom-target-guidance", *extra, expect=expect)


def test_atoms_merge_rewrites_inbound_refs_and_preserves_traceability(desk: Desk) -> None:
    source_path, target_path = _write_merge_atoms(desk)
    task_path = desk.root / "desk" / "tasks" / "task-ref.md"
    task_path.write_text("# Ref\n\nDepends on atom:atom-source-guidance today.\n", encoding="utf-8")

    result = _merge(desk)

    assert "Merged atom atom-source-guidance into atom-target-guidance" in result.stdout
    assert "Source kept as redirect stub: yes" in result.stdout
    assert "Inbound references rewritten: 1" in result.stdout
    assert "desk/tasks/task-ref.md:3" in result.stdout
    task_text = task_path.read_text(encoding="utf-8")
    assert "atom:atom-target-guidance" in task_text
    assert "atom:atom-source-guidance" not in task_text
    target_text = target_path.read_text(encoding="utf-8")
    assert "topic:target" in target_text and "topic:source" in target_text
    assert target_text.count("topic:merge") == 1
    assert "Keep canonical guidance on the surviving atom." in target_text
    assert "### Merged from atom:atom-source-guidance" in target_text
    assert "Original provenance: `docs/source-guidance.md`" in target_text
    assert "Prefer explicit redirects during knowledge refactors." in target_text
    source_text = source_path.read_text(encoding="utf-8")
    assert "This atom has been merged into atom:atom-target-guidance." in source_text
    assert "redirect stub" in source_text


def test_atoms_merge_blocks_question_conflicts_without_force(desk: Desk) -> None:
    source_path, target_path = _write_merge_atoms(desk, target_text=_MISMATCHED_TARGET_ATOM)
    original_source = source_path.read_text(encoding="utf-8")
    original_target = target_path.read_text(encoding="utf-8")

    result = _merge(desk, expect=1)

    out = result.stdout + result.stderr
    assert "Refusing to merge atom-source-guidance into atom-target-guidance" in out
    assert "five_wh_one_plus conflict (how vs why)" in out
    assert source_path.read_text(encoding="utf-8") == original_source
    assert target_path.read_text(encoding="utf-8") == original_target


def test_atoms_merge_force_allows_conflict_and_records_acknowledged_ambiguity(desk: Desk) -> None:
    source_path, target_path = _write_merge_atoms(desk, target_text=_MISMATCHED_TARGET_ATOM)

    result = _merge(desk, "--force")

    assert "Merge ambiguities acknowledged:" in result.stdout
    assert "five_wh_one_plus conflict (how vs why)" in result.stdout
    assert "### Merged from atom:atom-source-guidance" in target_path.read_text(encoding="utf-8")
    assert "This atom has been merged into atom:atom-target-guidance." in source_path.read_text(encoding="utf-8")


def test_atoms_merge_dedupes_source_answer_when_target_already_contains_it(desk: Desk) -> None:
    _write_merge_atoms(desk, target_text=_DEDUPE_TARGET_ATOM)

    result = _merge(desk)

    target_text = (desk.root / "desk" / "atoms" / "atom-target-guidance.md").read_text(encoding="utf-8")
    assert target_text.count("Prefer explicit redirects during knowledge refactors.") == 1
    assert "### Merged from atom:atom-source-guidance" not in target_text
    assert "Inbound references rewritten: 0" in result.stdout


def test_atoms_merge_rewrites_only_whole_atom_tokens(desk: Desk) -> None:
    _write_merge_atoms(desk)
    ref_path = desk.root / "desk" / "tasks" / "task-ref.md"
    ref_path.write_text(
        "# Ref\n\n"
        "Whole token atom:atom-source-guidance here.\n"
        "Longer token atom:atom-source-guidance-bar must stay.\n"
        "Suffixed token atom:atom-source-guidance.extended must stay.\n"
        "Prefixed token xatom:atom-source-guidance must stay.\n",
        encoding="utf-8",
    )

    result = _merge(desk)

    assert "Inbound references rewritten: 1" in result.stdout
    assert "desk/tasks/task-ref.md:3" in result.stdout
    for line in (4, 5, 6):
        assert f"desk/tasks/task-ref.md:{line}" not in result.stdout
    task_text = ref_path.read_text(encoding="utf-8")
    assert "Whole token atom:atom-target-guidance here." in task_text
    assert "Longer token atom:atom-source-guidance-bar must stay." in task_text
    assert "Suffixed token atom:atom-source-guidance.extended must stay." in task_text
    assert "Prefixed token xatom:atom-source-guidance must stay." in task_text


def test_atoms_merge_rewrites_both_mention_forms(desk: Desk) -> None:
    """`atom:atom-<slug>` en prosa y el slug pelado bajo «Related Atoms» son ambos referentes."""
    _write_merge_atoms(desk)
    related = desk.root / "desk" / "atoms" / "atom-related-guidance.md"
    related.write_text(
        "---\n"
        "id: atom-related-guidance\n"
        "title: Related Guidance\n"
        "five_wh_one_plus: how\n"
        "tags:\n"
        "- system:deskops\n"
        "- topic:merge\n"
        "provenance: docs/source-guidance.md\n"
        "---\n\n"
        "# Related Guidance\n\n"
        "## Answer\n\n"
        "Read next to the source guidance.\n\n"
        "## Related Atoms\n\n"
        "- `atom-source-guidance`\n",
        encoding="utf-8",
    )
    task_path = desk.root / "desk" / "tasks" / "task-ref.md"
    task_path.write_text("# Ref\n\nDepends on atom:atom-source-guidance today.\n", encoding="utf-8")

    result = _merge(desk)

    assert "Inbound references rewritten: 2" in result.stdout
    assert "desk/tasks/task-ref.md:3" in result.stdout
    assert "desk/atoms/atom-related-guidance.md:19" in result.stdout
    assert "Depends on atom:atom-target-guidance today." in task_path.read_text(encoding="utf-8")
    related_text = related.read_text(encoding="utf-8")
    assert "- `atom-target-guidance`" in related_text
    assert "atom-source-guidance" not in related_text


def test_atoms_merge_rewrites_both_mention_forms_without_a_store(tmp_path: Path) -> None:
    """La variante sin store del caso anterior: el escaneo de archivos, sin grafo del store."""
    root = tmp_path / "plain"
    root.mkdir()
    plain = Desk(root)
    plain.run("desk", "install", str(root))
    docs = root / "docs"
    docs.mkdir(parents=True, exist_ok=True)
    (docs / "source-guidance.md").write_text("Source guidance.\n", encoding="utf-8")
    (docs / "target-guidance.md").write_text("Target guidance.\n", encoding="utf-8")
    (root / "desk" / "atoms" / "atom-source-guidance.md").write_text(_SOURCE_ATOM, encoding="utf-8")
    (root / "desk" / "atoms" / "atom-target-guidance.md").write_text(_TARGET_ATOM, encoding="utf-8")
    related = root / "desk" / "atoms" / "atom-related-guidance.md"
    related.write_text(
        "---\n"
        "id: atom-related-guidance\n"
        "title: Related Guidance\n"
        "five_wh_one_plus: how\n"
        "tags:\n"
        "- system:deskops\n"
        "- topic:merge\n"
        "provenance: docs/source-guidance.md\n"
        "---\n\n"
        "# Related Guidance\n\n"
        "## Answer\n\n"
        "Read next to the source guidance.\n\n"
        "## Related Atoms\n\n"
        "- `atom-source-guidance`\n",
        encoding="utf-8",
    )
    task_path = root / "desk" / "tasks" / "task-ref.md"
    task_path.write_text("# Ref\n\nDepends on atom:atom-source-guidance today.\n", encoding="utf-8")

    result = plain.run("atoms", "merge", "atom-source-guidance", "--into", "atom-target-guidance")

    assert "Inbound references rewritten: 2" in result.stdout
    assert "- `atom-target-guidance`" in related.read_text(encoding="utf-8")
    assert "Depends on atom:atom-target-guidance today." in task_path.read_text(encoding="utf-8")
