"""Regression tests for the CLI gaps reported in desk/inbox/.

Covers the inbox note 20260827-160657 (CLI gaps): listing a desk's messages by
--root (today `deskops message list --root`), promote leaving orphan tracked
notes, and no drawer listing.

Drawer -> active task promotion was removed rather than repaired: the drawer
is loose by design and an active task is a compiled, fully authored bundle,
so a drawer item becomes a task only through `deskops add task`.
"""

from __future__ import annotations

from pathlib import Path

from deskops.surfaces.cli.main import main


def _install_desk(tmp_path: Path) -> None:
    assert main(["desk", "install", str(tmp_path)]) == 0


def _write_note(tmp_path: Path, stem: str, body: str) -> Path:
    note = tmp_path / "desk" / "inbox" / f"{stem}.md"
    note.parent.mkdir(parents=True, exist_ok=True)
    note.write_text(
        "---\nkind: suggestion\nstatus: open\n---\n\n" + body,
        encoding="utf-8",
    )
    return note


# ── message list --root ──────────────────────────────────────────────────────────────


def test_message_list_accepts_root_like_every_other_subcommand(tmp_path: Path, capsys) -> None:
    """The documented `--root .` invocation must list the desk's inbox notes;
    the parser once only accepted --desk-root, so it failed outright."""
    _install_desk(tmp_path)
    _write_note(tmp_path, "20260101-000000-suggestion-hello", "# Hello\n\nBody.\n")
    capsys.readouterr()

    assert main(["message", "list", "--root", str(tmp_path)]) == 0

    assert "Hello" in capsys.readouterr().out


def test_message_list_desk_root_wins_over_root(tmp_path: Path, capsys) -> None:
    """--desk-root is the more specific flag and must keep precedence."""
    _install_desk(tmp_path)
    other = tmp_path / "other"
    other.mkdir()
    _install_desk(other)
    _write_note(tmp_path, "20260101-000000-suggestion-in-root", "# InRoot\n\nBody.\n")
    _write_note(other, "20260101-000001-suggestion-in-desk-root", "# InDeskRoot\n\nBody.\n")
    capsys.readouterr()

    assert main(["message", "list", "--root", str(tmp_path), "--desk-root", str(other / "desk")]) == 0

    out = capsys.readouterr().out
    assert "InDeskRoot" in out
    assert "InRoot" not in out


# ── inbox -> drawer stays loose ──────────────────────────────────────────────


def test_inbox_to_drawer_keeps_the_note_body_loose(tmp_path: Path) -> None:
    _install_desk(tmp_path)
    _write_note(tmp_path, "20260101-000000-suggestion-plain", "# Plain\n\nRaw dump of context.\n")

    assert main(["promote", "inbox-to-drawer-task", "plain", "--root", str(tmp_path)]) == 0

    text = (tmp_path / "desk" / "drawer" / "tasks" / "task-plain.md").read_text(encoding="utf-8")
    assert "Raw dump of context." in text
    assert not (tmp_path / "desk" / "tasks" / "task-plain.md").exists()


def test_inbox_to_drawer_rejects_task_structure_flags(tmp_path: Path) -> None:
    """Goal/scope/validation are authored when a task is created, not injected
    while a note is still a loose drawer candidate."""
    _install_desk(tmp_path)
    _write_note(tmp_path, "20260101-000000-suggestion-shaped", "# Shaped\n\nBody.\n")

    assert main(["promote", "inbox-to-drawer-task", "shaped", "--root", str(tmp_path), "--goal", "X"]) != 0


def test_drawer_to_active_task_promotion_no_longer_exists(tmp_path: Path) -> None:
    """Drawer content is loose; a task is a compiled bundle. The old direct
    promotion filled every required field with generic placeholders, so it was
    removed: a drawer item becomes a task only via `deskops add task`."""
    _install_desk(tmp_path)
    drawer = tmp_path / "desk" / "drawer" / "tasks"
    drawer.mkdir(parents=True, exist_ok=True)
    (drawer / "task-loose.md").write_text("# Loose\n\nID: task-loose\nStatus: deferred\n", encoding="utf-8")

    assert main(["promote", "drawer-task-to-active-task", "loose", "--root", str(tmp_path)]) != 0
    assert not (tmp_path / "desk" / "tasks" / "task-loose.md").exists()


def test_list_tasks_does_not_surface_drawer_items(tmp_path: Path, capsys) -> None:
    """An available task is board-routed work, not a drawer item."""
    _install_desk(tmp_path)
    _write_note(tmp_path, "20260101-000000-suggestion-candidate", "# Candidate\n\nBody.\n")
    assert main(["promote", "inbox-to-drawer-task", "candidate", "--root", str(tmp_path)]) == 0
    capsys.readouterr()

    assert main(["list", "tasks", "--root", str(tmp_path)]) == 0

    assert "task-candidate" not in capsys.readouterr().out


# ── promote untracks the note ────────────────────────────────────────────────


def test_promote_untracks_the_note_from_the_store(tmp_path: Path) -> None:
    """Regression: promote unlinked the inbox file but left the tracked
    InboxNoteDoc entry behind, so `deskops status` reported it as an invalid
    missing document forever after."""
    from sldb.cli import main as sldb_main

    _install_desk(tmp_path)
    note = _write_note(tmp_path, "20260101-000000-suggestion-tracked", "# Tracked\n\nBody.\n")

    assert sldb_main(["stores", "init", "--path", str(tmp_path)]) == 0
    assert sldb_main(["models", "add", "deskops.core.models:InboxNoteDoc", "--store", str(tmp_path / ".sldb")]) == 0
    assert (
        sldb_main(
            [
                "docs",
                "track",
                str(note),
                "--model",
                "InboxNoteDoc",
                "--name",
                note.stem,
                "--store",
                str(tmp_path / ".sldb"),
                "--force",
            ]
        )
        == 0
    )
    assert _tracked_names(tmp_path) == [note.stem]

    assert main(["promote", "inbox-to-drawer-task", "tracked", "--root", str(tmp_path)]) == 0

    assert not note.exists()
    assert _tracked_names(tmp_path) == []


def _tracked_names(tmp_path: Path) -> list[str]:
    from sldb.store.io import load_documents_index, load_models_index, load_store_index

    names: list[str] = []
    for entry in load_store_index(tmp_path / ".sldb").models:
        models_idx = load_models_index(tmp_path / entry.models_index)
        names.extend(d.name for d in load_documents_index(tmp_path / models_idx.documents_index).documents)
    return sorted(names)


def test_promote_still_succeeds_without_a_store(tmp_path: Path) -> None:
    """A desk with no .sldb must still promote; untracking is best effort."""
    _install_desk(tmp_path)
    _write_note(tmp_path, "20260101-000000-suggestion-nostore", "# NoStore\n\nBody.\n")

    assert main(["promote", "inbox-to-drawer-task", "nostore", "--root", str(tmp_path)]) == 0

    assert (tmp_path / "desk" / "drawer" / "tasks" / "task-nostore.md").exists()


# ── add task --from-drawer ───────────────────────────────────────────────────


def _drawer_file(tmp_path: Path, relative: str, body: str = "# Loose idea\n\nUnstructured notes.\n") -> Path:
    path = tmp_path / "desk" / "drawer" / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8")
    return path


def _authored_task_argv(tmp_path: Path, *extra: str) -> list[str]:
    # --validation takes nargs="+", so it has to stay last.
    return [
        "add",
        "task",
        "--root",
        str(tmp_path),
        "--title",
        "Authored From Drawer",
        "--task-type",
        "task.docs",
        "--goal",
        "G.",
        "--scope",
        "S.",
        "--implementation-path",
        "I.",
        "--done-when",
        "D.",
        *extra,
        "--validation",
        "pytest",
    ]


def _task_doc(tmp_path: Path, task_id: str) -> dict:
    from sldb.runtime.validation import extract_model_data

    from deskops.core.models import TaskDoc

    return extract_model_data(TaskDoc, (tmp_path / "desk" / "tasks" / f"{task_id}.md").read_text(encoding="utf-8"))


def test_add_task_from_drawer_records_source_and_keeps_the_file(tmp_path: Path) -> None:
    _install_desk(tmp_path)
    source = _drawer_file(tmp_path, "tasks/task-loose-idea.md")

    assert main(_authored_task_argv(tmp_path, "--from-drawer", "loose-idea")) == 0

    doc = _task_doc(tmp_path, "task-authored-from-drawer")
    assert doc["from_drawer"] == "desk/drawer/tasks/task-loose-idea.md"
    assert source.exists(), "the drawer file is kept for manual cleanup"


def test_add_task_from_drawer_resolves_any_drawer_subfolder(tmp_path: Path) -> None:
    """The drawer holds features, issues and questions, not only tasks."""
    _install_desk(tmp_path)
    _drawer_file(tmp_path, "features/feature-shiny.md")

    assert main(_authored_task_argv(tmp_path, "--from-drawer", "feature-shiny")) == 0

    assert _task_doc(tmp_path, "task-authored-from-drawer")["from_drawer"] == "desk/drawer/features/feature-shiny.md"


def test_add_task_from_drawer_rejects_an_unknown_selector(tmp_path: Path) -> None:
    _install_desk(tmp_path)

    assert main(_authored_task_argv(tmp_path, "--from-drawer", "nothing-like-this")) != 0
    assert not (tmp_path / "desk" / "tasks" / "task-authored-from-drawer.md").exists()


def test_add_task_from_drawer_rejects_an_ambiguous_selector(tmp_path: Path) -> None:
    _install_desk(tmp_path)
    _drawer_file(tmp_path, "tasks/task-idea-one.md")
    _drawer_file(tmp_path, "features/feature-idea-two.md")

    assert main(_authored_task_argv(tmp_path, "--from-drawer", "idea")) != 0
    assert not (tmp_path / "desk" / "tasks" / "task-authored-from-drawer.md").exists()


def test_add_task_from_drawer_rejects_paths_outside_the_drawer(tmp_path: Path) -> None:
    _install_desk(tmp_path)

    assert main(_authored_task_argv(tmp_path, "--from-drawer", "desk/tasks/Board.md")) != 0
    assert not (tmp_path / "desk" / "tasks" / "task-authored-from-drawer.md").exists()


def test_from_drawer_survives_replacing_references(tmp_path: Path) -> None:
    """Why the origin is its own field: closeout replaces the whole
    references list via `deskops edit task <id> references ...`."""
    _install_desk(tmp_path)
    _drawer_file(tmp_path, "tasks/task-loose-idea.md")
    assert main(_authored_task_argv(tmp_path, "--from-drawer", "loose-idea")) == 0

    assert (
        main(
            [
                "edit",
                "task",
                "task-authored-from-drawer",
                "references",
                '["pytest tests/x.py"]',
                "--root",
                str(tmp_path),
            ]
        )
        == 0
    )

    doc = _task_doc(tmp_path, "task-authored-from-drawer")
    assert doc["references"] == ["pytest tests/x.py"]
    assert doc["from_drawer"] == "desk/drawer/tasks/task-loose-idea.md"


def test_tasks_not_from_the_drawer_do_not_carry_the_field(tmp_path: Path) -> None:
    """from_drawer is written only when set, so every task already tracked in
    every desk keeps byte-identical content and an unchanged hash."""
    _install_desk(tmp_path)

    assert main(_authored_task_argv(tmp_path)) == 0

    text = (tmp_path / "desk" / "tasks" / "task-authored-from-drawer.md").read_text(encoding="utf-8")
    assert "from_drawer" not in text


def test_show_task_reports_the_drawer_origin(tmp_path: Path, capsys) -> None:
    _install_desk(tmp_path)
    _drawer_file(tmp_path, "tasks/task-loose-idea.md")
    assert main(_authored_task_argv(tmp_path, "--from-drawer", "loose-idea")) == 0
    capsys.readouterr()

    assert main(["show", "task", "task-authored-from-drawer", "--root", str(tmp_path)]) == 0

    assert "From drawer: desk/drawer/tasks/task-loose-idea.md" in capsys.readouterr().out


# ── drawer remove ────────────────────────────────────────────────────────────


def _drawer_board(tmp_path: Path) -> Path:
    board = tmp_path / "desk" / "drawer" / "tasks" / "Board.md"
    board.parent.mkdir(parents=True, exist_ok=True)
    board.write_text(
        "# Drawer Board\n\n"
        "Deferred task backlog:\n\n"
        "- `task-keep-me` — kept entry\n"
        "- `task-loose-idea` — removed entry (**blocked**)\n"
        "- `task-keep-me-too` — another kept entry\n",
        encoding="utf-8",
    )
    return board


def test_drawer_remove_deletes_the_entry_and_its_board_bullets(tmp_path: Path) -> None:
    _install_desk(tmp_path)
    entry = _drawer_file(tmp_path, "tasks/task-loose-idea.md")
    board = _drawer_board(tmp_path)

    assert main(["drawer", "remove", "loose-idea", "--root", str(tmp_path)]) == 0

    assert not entry.exists()
    text = board.read_text(encoding="utf-8")
    assert "task-loose-idea" not in text
    assert "- `task-keep-me` — kept entry" in text
    assert "- `task-keep-me-too` — another kept entry" in text


def test_drawer_remove_alerts_each_reference_it_leaves_behind(tmp_path: Path, capsys) -> None:
    """The stem bullet goes with the entry; the path bullet and a task naming the entry stay, each
    reported on stderr (no rewrite, exit unchanged)."""
    _install_desk(tmp_path)
    # The id makes the entry the graph node `task:task-loose-idea` the bullets and the task name.
    entry = _drawer_file(
        tmp_path, "tasks/task-loose-idea.md", "---\nid: task-loose-idea\n---\n\n# Loose idea\n\nNotes.\n"
    )
    board = _drawer_board(tmp_path)
    board.write_text(
        board.read_text(encoding="utf-8") + "- `tasks/task-loose-idea.md` — path bullet\n", encoding="utf-8"
    )
    task = tmp_path / "desk" / "tasks" / "task-ref.md"
    task.write_text("# Ref\n\n## Related Tasks\n\n- task-loose-idea\n", encoding="utf-8")
    capsys.readouterr()

    assert main(["drawer", "remove", "loose-idea", "--root", str(tmp_path)]) == 0
    captured = capsys.readouterr()

    assert not entry.exists()
    assert "Removed drawer entry desk/drawer/tasks/task-loose-idea.md" in captured.out
    assert "alert" not in captured.out
    assert captured.err.splitlines() == [
        "alert: desk/drawer/tasks/task-loose-idea.md still referenced by desk/drawer/tasks/Board.md",
        "alert: desk/drawer/tasks/task-loose-idea.md still referenced by desk/tasks/task-ref.md",
    ]
    assert "- `tasks/task-loose-idea.md` — path bullet" in board.read_text(encoding="utf-8")
    assert "- task-loose-idea" in task.read_text(encoding="utf-8")


def test_drawer_remove_refuses_when_an_active_task_records_the_entry(tmp_path: Path, capsys) -> None:
    _install_desk(tmp_path)
    entry = _drawer_file(tmp_path, "tasks/task-loose-idea.md")
    board = _drawer_board(tmp_path)
    assert main(_authored_task_argv(tmp_path, "--from-drawer", "loose-idea")) == 0
    capsys.readouterr()

    assert main(["drawer", "remove", "loose-idea", "--root", str(tmp_path)]) != 0

    assert entry.exists()
    assert "- `task-loose-idea` — removed entry (**blocked**)" in board.read_text(encoding="utf-8")
    assert "task-authored-from-drawer" in capsys.readouterr().out


def test_drawer_remove_force_skips_the_active_task_check(tmp_path: Path) -> None:
    _install_desk(tmp_path)
    entry = _drawer_file(tmp_path, "tasks/task-loose-idea.md")
    board = _drawer_board(tmp_path)
    assert main(_authored_task_argv(tmp_path, "--from-drawer", "loose-idea")) == 0

    assert main(["drawer", "remove", "loose-idea", "--force", "--root", str(tmp_path)]) == 0

    assert not entry.exists()
    assert "task-loose-idea" not in board.read_text(encoding="utf-8")
    assert (tmp_path / "desk" / "tasks" / "task-authored-from-drawer.md").exists()


def test_drawer_remove_untracks_the_entry_from_the_store(tmp_path: Path) -> None:
    from sldb.cli import main as sldb_main

    _install_desk(tmp_path)
    entry = _drawer_file(
        tmp_path,
        "tasks/task-tracked.md",
        "---\nkind: suggestion\ncreated_at: 2026-10-18T00:00:00\nstatus: open\n---\n\n# Tracked\n\nBody.\n",
    )
    assert sldb_main(["stores", "init", "--path", str(tmp_path)]) == 0
    assert sldb_main(["models", "add", "deskops.core.models:InboxNoteDoc", "--store", str(tmp_path / ".sldb")]) == 0
    assert (
        sldb_main(
            [
                "docs",
                "track",
                str(entry),
                "--model",
                "InboxNoteDoc",
                "--name",
                entry.stem,
                "--store",
                str(tmp_path / ".sldb"),
                "--force",
            ]
        )
        == 0
    )
    assert _tracked_names(tmp_path) == [entry.stem]

    assert main(["drawer", "remove", "tracked", "--root", str(tmp_path)]) == 0

    assert not entry.exists()
    assert _tracked_names(tmp_path) == []


# ── drawer remove: plans, assets, yml entries, reason/ref ────────────────────


def test_drawer_remove_retires_a_whole_plan_by_name_and_by_path(tmp_path: Path) -> None:
    _install_desk(tmp_path)
    board = _drawer_board(tmp_path)
    board.write_text(board.read_text(encoding="utf-8") + "- `mi-plan` — plan bullet\n", encoding="utf-8")
    for name in ("mi-plan", "otro-plan"):
        plan = tmp_path / "desk" / "drawer" / "plans" / name
        (plan / "nodes").mkdir(parents=True)
        (plan / "dag.yaml").write_text("nodes: []\n", encoding="utf-8")
        (plan / "nodes" / "n01.md").write_text("# n01\n", encoding="utf-8")

    assert main(["drawer", "remove", "mi-plan", "--root", str(tmp_path)]) == 0
    assert not (tmp_path / "desk" / "drawer" / "plans" / "mi-plan").exists()
    assert "mi-plan" not in board.read_text(encoding="utf-8")
    assert main(["drawer", "remove", "desk/drawer/plans/otro-plan", "--root", str(tmp_path)]) == 0
    assert not (tmp_path / "desk" / "drawer" / "plans" / "otro-plan").exists()


def test_drawer_remove_of_an_issue_removes_its_assets(tmp_path: Path) -> None:
    _install_desk(tmp_path)
    issues = tmp_path / "desk" / "drawer" / "issues"
    (issues / "assets" / "issue-a").mkdir(parents=True)
    (issues / "assets" / "issue-a" / "shot.png").write_bytes(b"png")
    (issues / "assets" / "issue-b").mkdir(parents=True)
    (issues / "assets" / "issue-b" / "shot.png").write_bytes(b"png")
    (issues / "issue-a.md").write_text("# A\n\n![x](assets/issue-a/shot.png)\n", encoding="utf-8")
    (issues / "issue-b.md").write_text("# B\n\n![x](assets/issue-b/shot.png)\n", encoding="utf-8")
    (tmp_path / "desk" / "tasks" / "task-ref.md").write_text("# Ref\n\nSee assets/issue-b/shot.png\n", encoding="utf-8")

    assert main(["drawer", "remove", "issue-a", "--root", str(tmp_path)]) == 0
    assert not (issues / "assets" / "issue-a").exists()
    assert main(["drawer", "remove", "issue-b", "--root", str(tmp_path)]) == 0
    assert (issues / "assets" / "issue-b" / "shot.png").exists()


def test_drawer_remove_resolves_a_yml_entry_by_stem(tmp_path: Path) -> None:
    _install_desk(tmp_path)
    entry = tmp_path / "desk" / "drawer" / "features" / "macro-01-cli-gateway.yml"
    entry.parent.mkdir(parents=True)
    entry.write_text("title: macro\n", encoding="utf-8")

    assert main(["drawer", "remove", "macro-01-cli-gateway", "--root", str(tmp_path)]) == 0
    assert not entry.exists()


def test_drawer_remove_records_reason_and_ref(tmp_path: Path, capsys) -> None:
    _install_desk(tmp_path)
    _drawer_file(tmp_path, "tasks/task-loose-idea.md")
    capsys.readouterr()

    assert (
        main(["drawer", "remove", "loose-idea", "--reason", "Superseded", "--ref", "abc123", "--root", str(tmp_path)])
        == 0
    )
    out = capsys.readouterr().out
    assert "Reason: Superseded" in out
    assert "Refs: abc123" in out


def test_retire_accepts_an_orphan_issue_asset(tmp_path: Path) -> None:
    _install_desk(tmp_path)
    assets = tmp_path / "desk" / "drawer" / "issues" / "assets" / "gone-issue"
    assets.mkdir(parents=True)
    shot = assets / "shot.png"
    shot.write_bytes(b"png")
    (tmp_path / "desk" / "drawer" / "issues" / "alive.md").write_text("# Alive\n", encoding="utf-8")
    live = tmp_path / "desk" / "drawer" / "issues" / "assets" / "alive"
    live.mkdir()
    (live / "a.png").write_bytes(b"png")

    argv = ["retire", "--reason", "Orphan", "--ref", "desk/drawer/README.md", "--root", str(tmp_path)]
    assert main(["retire", str(live / "a.png"), *argv[1:]]) != 0
    assert main(["retire", str(shot), *argv[1:]]) == 0
    assert not shot.exists()
