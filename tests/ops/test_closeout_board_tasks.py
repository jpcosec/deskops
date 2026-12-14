"""Closing a task also removes its route from ``Board.tasks`` in the same commit.

The computed board already drops a deleted task file, but the legacy
``Board.tasks`` list in ``desk/tasks/Board.md`` kept naming it: dead routes
accumulated (specIR had four). Every close mode (commit, resolved-by,
supersede, retire) must purge the entry from the Board document it carries,
in the closing commit itself. And ``deskops edit board <id>`` must resolve a
board by its frontmatter ``id`` (``board-001``), not only by its file name
(``Board.md``).
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # tests/: the closeout_desk helpers

from closeout_desk import git as _git  # noqa: E402
from closeout_desk import make_repo as _make_repo  # noqa: E402
from closeout_desk import write as _write  # noqa: E402
from closeout_desk import write_board as _write_board  # noqa: E402

from deskops.core import doc_access  # noqa: E402
from deskops.core.models.board import BoardDoc  # noqa: E402
from deskops.surfaces.cli.main import main  # noqa: E402


def _write_task(
    root: Path,
    task_id: str,
    *,
    status: str = "active",
    node: str = "ritual-testing",
    history: str = "- task_hands_to_testing\n",
) -> None:
    _write(
        root / "desk" / "tasks" / f"{task_id}.md",
        f"""---
id: {task_id}
status: {status}
summary: ''
tags: []
current_node: {node}
history:
{history}references: []
depends_on: []
pills: []
files: []
inherits_from: []
inherit_acceptance_context: false
atoms: []
---

# {task_id}

## Rationale

Synthetic task for the board purge.

## Goal

Close it and leave the board clean.

## Scope

Stay scoped.

## Implementation Path

Close it.

## Validation

- pytest

## Done When

Closed.
""",
    )


def _board_tasks(root: Path) -> list[str]:
    return list(doc_access.read_doc(root / "desk" / "tasks" / "Board.md", BoardDoc).get("tasks") or [])


def _commit_board(root: Path, *task_ids: str) -> None:
    _write_board(root, task_ids[0])
    if len(task_ids) > 1:
        board = root / "desk" / "tasks" / "Board.md"
        board.write_text(
            board.read_text(encoding="utf-8").replace(
                f"- desk/tasks/{task_ids[0]}.md\n",
                "".join(f"- desk/tasks/{task_id}.md\n" for task_id in task_ids),
            ),
            encoding="utf-8",
        )
    _git(root, "add", "desk/tasks")
    _git(root, "commit", "-q", "-m", "add tasks and board")


def _assert_board_purged(root: Path, closed: str, kept: str | None = None) -> None:
    tasks = _board_tasks(root)
    assert f"desk/tasks/{closed}.md" not in tasks
    if kept is not None:
        assert f"desk/tasks/{kept}.md" in tasks
    committed = _git(root, "show", "--name-only", "--format=", "HEAD").split()
    assert "desk/tasks/Board.md" in committed
    assert _git(root, "status", "--porcelain") == ""


def test_closeout_supersede_purges_the_closed_task_from_board_tasks(tmp_path: Path, capsys) -> None:
    root = _make_repo(tmp_path)
    _write_task(root, "task-x")
    _write_task(root, "task-y")
    _commit_board(root, "task-x", "task-y")
    ref = _git(root, "rev-parse", "HEAD")

    rc = main(["closeout", "supersede", "--root", str(root), "--task", "task-x", "--reason", "gone", "--ref", ref])

    assert rc == 0, capsys.readouterr().out
    _assert_board_purged(root, "task-x", kept="task-y")


def test_closeout_supersede_many_purges_every_closed_task_from_board_tasks(tmp_path: Path, capsys) -> None:
    root = _make_repo(tmp_path)
    _write_task(root, "task-x")
    _write_task(root, "task-y")
    _write_task(root, "task-z")
    _commit_board(root, "task-x", "task-y", "task-z")
    ref = _git(root, "rev-parse", "HEAD")

    rc = main(
        [
            "closeout",
            "supersede",
            "--root",
            str(root),
            "--task",
            "task-x",
            "--task",
            "task-y",
            "--reason",
            "gone",
            "--ref",
            ref,
        ]
    )

    assert rc == 0, capsys.readouterr().out
    assert _board_tasks(root) == ["desk/tasks/task-z.md"]
    committed = _git(root, "show", "--name-only", "--format=", "HEAD").split()
    assert "desk/tasks/Board.md" in committed
    assert _git(root, "status", "--porcelain") == ""


def test_closeout_retire_purges_the_closed_task_from_board_tasks(tmp_path: Path, capsys) -> None:
    root = _make_repo(tmp_path)
    _write_task(root, "task-x", status="resolved", node="ritual-execution", history="")
    _commit_board(root, "task-x")
    ref = _git(root, "rev-parse", "HEAD")

    rc = main(
        ["closeout", "retire", "--root", str(root), "--task", "task-x", "--reason", "already resolved", "--ref", ref]
    )

    assert rc == 0, capsys.readouterr().out
    _assert_board_purged(root, "task-x")


def test_closeout_commit_manual_purges_the_closed_task_from_board_tasks(lifecycle_desk: Path, capsys) -> None:
    from activation_receipts import accept_receipts
    from closeout_desk import store_repo

    from deskops.operations import DeskopsOperations

    root = store_repo(lifecycle_desk)
    task_id = (
        DeskopsOperations(root)
        .create_task_bundle(
            {
                "title": "Sin paths",
                "goal": "g",
                "scope": "s",
                "implementation_path": "i",
                "done_when": "d",
                "validation": ["echo ok"],
                "task_type": "task.external",
            }
        )
        .task_id
    )
    assert main(["edit", "task", task_id, "references", '["https://example.com/e"]', "--root", str(root)]) == 0
    board_path = root / "desk" / "tasks" / "Board.md"
    payload = doc_access.read_doc(board_path, BoardDoc)
    payload["tasks"] = [f"desk/tasks/{task_id}.md"]
    doc_access.write_doc(root, board_path, BoardDoc, payload)
    accept_receipts(root, task_id)
    for _ in range(2):
        assert main(["advance", "task", task_id, "--root", str(root)]) == 0
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "task")
    assert main(["closeout", "verify", "--task", task_id, "--root", str(root)]) == 0
    capsys.readouterr()

    rc = main(["closeout", "commit", "--root", str(root), "--task", task_id, "--no-run", "--reason", "sin paths"])

    assert rc == 0, capsys.readouterr().out
    _assert_board_purged(root, task_id)


def test_closeout_resolved_by_purges_the_closed_task_from_board_tasks(lifecycle_desk: Path, capsys) -> None:
    root = lifecycle_desk
    from deskops.operations import DeskopsOperations

    task_id = (
        DeskopsOperations(root)
        .create_task_bundle(
            {
                "title": "Board purge",
                "goal": "g",
                "scope": "s",
                "implementation_path": "i",
                "done_when": "d",
                "validation": ["pytest"],
                "task_type": "task.code",
            }
        )
        .task_id
    )
    task_path = root / "desk" / "tasks" / f"{task_id}.md"
    text = task_path.read_text(encoding="utf-8")
    text = text.replace("status: draft\n", "status: draft\n", 1)
    text = text.replace("current_node: ritual-execution\n", "current_node: ritual-closeout\n", 1)
    text = text.replace("history: []\n", "history:\n- task_hands_to_testing\n- task_hands_to_closeout\n", 1)
    task_path.write_text(text, encoding="utf-8")
    board_path = root / "desk" / "tasks" / "Board.md"
    payload = doc_access.read_doc(board_path, BoardDoc)
    payload["tasks"] = [f"desk/tasks/{task_id}.md"]
    doc_access.write_doc(root, board_path, BoardDoc, payload)
    (root / "tests").mkdir(exist_ok=True)
    (root / "tests" / "test_gateway.py").write_text("def test_gateway():\n    assert True\n", encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "task on board and its test")
    head = _git(root, "rev-parse", "HEAD")

    rc = main(
        [
            "closeout",
            "resolved-by",
            "--root",
            str(root),
            "--task",
            task_id,
            "--reason",
            "work entered",
            "--ref",
            head,
            "--test",
            "tests/test_gateway.py",
        ]
    )

    assert rc == 0, capsys.readouterr().out
    _assert_board_purged(root, task_id)


def test_edit_board_resolves_the_board_by_its_id_on_a_seeded_desk(lifecycle_desk: Path, capsys) -> None:
    root = lifecycle_desk  # desk/tasks/Board.md with id: board-001

    rc = main(["edit", "board", "board-001", "scope", "nueva", "--root", str(root)])

    assert rc == 0, capsys.readouterr().out
    payload = doc_access.read_doc(root / "desk" / "tasks" / "Board.md", BoardDoc)
    assert payload["scope"] == "nueva"


def test_edit_board_resolves_the_board_by_its_id_without_a_store(tmp_path: Path) -> None:
    root = _make_repo(tmp_path)
    _write_board(root, "task-x")  # id: board-tasks, file Board.md

    _model, path, _kind = doc_access.editable_artifact(root, "board", "board-tasks")

    assert path == root / "desk" / "tasks" / "Board.md"
