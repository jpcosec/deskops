"""A store-backed repo for the closeout tests that write their task by hand (CC33b).

The closeout gate is the task type's ``rule-closeout-<type>`` (a ``RuleDoc`` of the desk's
store) evaluated on the evidence receipts ``deskops closeout verify`` writes, so a task can only
close in a repo whose store carries the lifecycle graph and tracks the task. ``store_repo``
turns the ``lifecycle_desk`` fixture (what ``deskops init`` leaves) into the repo those tests
used to build by hand: ``seed.txt`` and ``.gitignore`` committed with the desk. ``track_task``
tracks a hand-written task under the model of its ``task_type`` (``TaskDoc`` without one).
"""

from __future__ import annotations

import contextlib
import io
import json
import subprocess
import sys
from pathlib import Path

import yaml

from deskops.core import doc_access
from deskops.core.models import TaskDoc
from deskops.core.models.review import ReviewDoc
from deskops.core.models.task_types import TASK_TYPE_MODELS
from deskops.core.paths import package_pythonpath
from deskops.operations import DeskopsOperations
from deskops.surfaces.cli.main import main


def git(root: Path, *argv: str) -> str:
    return subprocess.run(["git", *argv], cwd=root, capture_output=True, text=True, check=True).stdout.strip()


def write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def make_repo(tmp_path: Path) -> Path:
    """A git repo with a committed ``seed.txt``/.gitignore and nothing else (no store)."""
    root = tmp_path / "repo"
    root.mkdir()
    git(root, "init", "-q")
    git(root, "config", "user.email", "test@example.com")
    git(root, "config", "user.name", "Test")
    (root / "seed.txt").write_text("seed\n", encoding="utf-8")
    (root / ".gitignore").write_text(".deskops.log\n.sldb/core/\n", encoding="utf-8")
    git(root, "add", "seed.txt", ".gitignore")
    git(root, "commit", "-q", "-m", "seed")
    return root


def write_atom(root: Path, atom_id: str = "atom-evidence") -> None:
    write(
        root / "desk" / "atoms" / f"{atom_id}.md",
        f"""---
id: {atom_id}
title: Evidence Atom
five_wh_one_plus: what
tags: []
provenance: null
---

# Evidence Atom

## Answer

Closeout evidence.
""",
    )


def write_task(root: Path, references: list[str], files: list[str], *, task_id: str = "task-x") -> None:
    write(
        root / "desk" / "tasks" / f"{task_id}.md",
        f"""---
id: {task_id}
status: active
current_node: ritual-testing
history:
- task_hands_to_testing
references:
{yaml.safe_dump(references, sort_keys=False).rstrip()}
depends_on: []
pills: []
files:
{yaml.safe_dump(files, sort_keys=False).rstrip()}
checklists: []
tags: []
---

# Task X

## Rationale

Not provided.

## Goal

Verify closeout.

## Scope

Stay scoped.

## Implementation Path

Implement verify.

## Validation

- pytest

## Done When

Verified.
""",
    )


def write_board(root: Path, task_id: str = "task-x") -> None:
    write(
        root / "desk" / "tasks" / "Board.md",
        f"""---
id: board-tasks
scope: desk
tasks:
- desk/tasks/{task_id}.md
pills: []
rituals: []
tags: []
---

# Repo Board

## Purpose

Route the active task.

## Notes

No additional notes.

## Task Details
""",
    )


def run_closeout_cli(root: Path, command: str, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "deskops", "closeout", command, "--root", str(root), "--task", "task-x", *args],
        capture_output=True,
        text=True,
    )


def store_repo(root: Path) -> Path:
    """``lifecycle_desk`` with a committed ``seed.txt``, ``.gitignore`` and desk."""
    (root / "seed.txt").write_text("seed\n", encoding="utf-8")
    # The store's cache and runtime stay out of git, as in a real desk.
    (root / ".gitignore").write_text(".deskops.log\n.sldb_cache/\n.sldb/runtime/\n.sldb/core/\n", encoding="utf-8")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "seed")
    return root


def track_task(root: Path, task_id: str) -> None:
    """Track ``desk/tasks/<task_id>.md`` under the model its ``task_type`` names."""
    path = root / "desk" / "tasks" / f"{task_id}.md"
    task_type = str(doc_access.read_doc(path, TaskDoc).get("task_type") or "")
    doc_access.track_created_document(root, TASK_TYPE_MODELS.get(task_type, TaskDoc), path, task_id)


RECEIPT_ATOM = "atom-closeout-receipts"
RECEIPT_TEST_FILE = "tests/test_feature.py"


def run_cli(argv: list[str]) -> tuple[int, str]:
    """Run the deskops CLI in process and capture (exit code, combined output)."""
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
        code = main(argv)
    return code, out.getvalue()


def receipt_desk(root: Path, *, with_commit: bool = True) -> str:
    """A task.code task referencing an existing test, an atom and (optionally) a HEAD commit.

    Moved out of ``tests/test_closeout_evidence_receipts.py`` so the new suite
    (``tests/core``) no longer imports from the old suite it is retiring: the
    helpers the scenarios share live in this support module, not in a test file.
    """
    from sldb.api import track_document_file

    atom = root / "desk" / "atoms" / f"{RECEIPT_ATOM}.md"
    atom.parent.mkdir(parents=True, exist_ok=True)
    atom.write_text(
        f"---\nid: {RECEIPT_ATOM}\ntitle: Receipts atom\nfive_wh_one_plus: what\ntags: []\n---\n\n"
        "# Receipts atom\n\n## Answer\n\nVerify writes receipts.\n",
        encoding="utf-8",
    )
    track_document_file(root / ".sldb", "AtomDoc", atom, name=RECEIPT_ATOM, pythonpath=package_pythonpath(), force=True)
    test = root / RECEIPT_TEST_FILE
    test.parent.mkdir(parents=True, exist_ok=True)
    test.write_text("def test_feature() -> None:\n    assert True\n", encoding="utf-8")
    git(root, "add", "--", RECEIPT_TEST_FILE)
    git(root, "commit", "-q", "-m", "feature")
    sha = git(root, "rev-parse", "--short", "HEAD")
    task_id = (
        DeskopsOperations(root)
        .create_task_bundle(
            {
                "title": "Receipts",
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
    references = [RECEIPT_TEST_FILE, RECEIPT_ATOM, *([sha] if with_commit else [])]
    code, out = run_cli(["edit", "task", task_id, "references", json.dumps(references), "--root", str(root)])
    assert code == 0, out
    return task_id


def evidence_receipts(root: Path, task_id: str) -> dict[str, dict]:
    """The ``evidence-*`` ReviewDocs ``closeout verify`` wrote for ``task_id``."""
    directory = root / "desk" / "reviews" / task_id
    return {path.stem: doc_access.read_doc(path, ReviewDoc) for path in sorted(directory.glob("evidence-*.md"))}


def write_lifecycle_task(root: Path, task_id: str = "task-x") -> None:
    write(
        root / "desk" / "tasks" / f"{task_id}.md",
        f"""---
id: {task_id}
status: active
summary: ''
tags: []
current_node: ritual-testing
history:
- task_hands_to_testing
references: []
depends_on: []
pills: []
files: []
task_type: implementation
inherits_from: []
inherit_acceptance_context: false
atoms: []
---

# Task X

## Rationale

The subject was removed.

## Goal

Close it honestly.

## Scope

Stay scoped.

## Implementation Path

Supersede it.

## Validation

- pytest

## Done When

Closed.
""",
    )
