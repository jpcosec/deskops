"""Closing routes take their closing edge with sldb's primitive (``lifecycle.take``).

``closeout supersede`` and ``closeout resolved-by`` used to only *check* the manual
closing edge by hand (node, condition, declared effects) and then delete the task in
the closing commit. Now the close takes the edge with ``take_transition`` inside its
own transaction before deleting the task, so the write that moves ``current_node`` /
``status`` / ``history`` is the machine's, its checks included (``on_write`` rules).
When the primitive cannot take the edge -- an activation rule blocks it, the taken
payload does not validate, the desk graph does not declare it -- the close keeps the
untaken path exactly as before: the manual closes remain escapes from the gates,
with their own evidence, and legacy tasks the model rejects still close.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
from closeout_desk import store_repo
from sldb.core.exceptions import SLDBRuleViolationError

from deskops.core.closure import ClosureService
from deskops.core.paths import package_pythonpath
from deskops.operations import DeskopsOperations
from deskops.surfaces.cli.main import main


def _git(root: Path, *argv: str) -> str:
    return subprocess.run(["git", *argv], cwd=root, capture_output=True, text=True, check=True).stdout.strip()


def _create(root: Path, task_type: str, title: str = "Macro") -> str:
    return (
        DeskopsOperations(root)
        .create_task_bundle(
            {
                "title": title,
                "goal": "g",
                "scope": "s",
                "implementation_path": "i",
                "done_when": "d",
                "validation": ["echo ok"],
                "task_type": task_type,
            }
        )
        .task_id
    )


def _commit_task(root: Path) -> str:
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "task")
    return _git(root, "rev-parse", "HEAD")


def test_supersede_takes_the_edge_so_an_on_write_rule_blocks_the_close(
    lifecycle_desk: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The taken payload (status superseded) violates an on_write error rule the desk
    adds: the save ``take_transition`` makes refuses it and the whole close rolls back.
    Without taking the edge no save of the task ever ran and the close succeeded."""
    from sldb.api import track_document_file

    root = store_repo(lifecycle_desk)
    task_id = _create(root, "task.aggregate")
    head = _commit_task(root)
    rule = root / "desk" / "lifecycle" / "rule-taken-status.md"
    rule.write_text(
        "---\n"
        "subject: model <= TaskDoc\n"
        "where: ''\n"
        'condition: status = "draft"\n'
        "severity: error\n"
        "moment: on_write\n"
        "message: 'A taken task never stays draft; this rule names the taken write.'\n"
        "---\n\n"
        "# Taken status\n",
        encoding="utf-8",
    )
    track_document_file(
        root / ".sldb", "RuleDoc", rule, name="rule-taken-status", pythonpath=package_pythonpath(), force=True
    )
    _git(root, "add", "-A", "--", "desk/lifecycle/rule-taken-status.md", ".sldb")
    _git(root, "commit", "-q", "-m", "rule")
    head = _git(root, "rev-parse", "HEAD")
    capsys.readouterr()

    service = ClosureService(root, DeskopsOperations(root))
    with pytest.raises(SLDBRuleViolationError):
        service.close_superseded(task_id, reason="el asunto ya no existe", refs=["seed.txt"])

    assert (root / "desk" / "tasks" / f"{task_id}.md").is_file()
    assert _git(root, "rev-parse", "HEAD") == head


def test_supersede_takes_the_edge_and_closes_in_one_commit(
    lifecycle_desk: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A task.aggregate at execution (its activation rule holds on empty depends_on)
    supersedes through the taken edge, in the one closing commit as before."""
    root = store_repo(lifecycle_desk)
    task_id = _create(root, "task.aggregate")
    _commit_task(root)
    capsys.readouterr()

    rc = main(
        [
            "closeout",
            "supersede",
            "--root",
            str(root),
            "--task",
            task_id,
            "--reason",
            "el asunto ya no existe",
            "--ref",
            "seed.txt",
        ]
    )

    out = capsys.readouterr().out
    assert rc == 0, out
    assert not (root / "desk" / "tasks" / f"{task_id}.md").exists()
    assert _git(root, "log", "-1", "--format=%(trailers:key=Closeout-Mode,valueonly)") == "superseded"
    assert _git(root, "status", "--porcelain") == ""


def test_supersede_of_a_never_activated_task_closes_as_before(
    lifecycle_desk: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A fresh task.external has no activation receipts: the primitive cannot take the
    edge from ritual-execution, and the manual close keeps its untaken path (it is an
    escape route with its own evidence, not a gated advance)."""
    root = store_repo(lifecycle_desk)
    task_id = _create(root, "task.external", title="Externa")
    _commit_task(root)
    capsys.readouterr()

    rc = main(
        [
            "closeout",
            "supersede",
            "--root",
            str(root),
            "--task",
            task_id,
            "--reason",
            "el asunto ya no existe",
            "--ref",
            "seed.txt",
        ]
    )

    out = capsys.readouterr().out
    assert rc == 0, out
    assert not (root / "desk" / "tasks" / f"{task_id}.md").exists()
    assert _git(root, "log", "-1", "--format=%(trailers:key=Closeout-Mode,valueonly)") == "superseded"
