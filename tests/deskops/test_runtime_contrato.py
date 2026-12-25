"""R7: deskops prepares the run folder and reads started/result written by the runtime."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from deskops.documents import create
from deskops.surfaces.cli import build_app


def _ok(*argv: str) -> None:
    with pytest.raises(SystemExit) as done:
        build_app()(list(argv))
    assert done.value.code == 0


def _json_out(capsys: pytest.CaptureFixture[str], *argv: str) -> dict:
    _ok(*argv, "--format", "json")
    return json.loads(capsys.readouterr().out)


def test_dispatch_prepare_contract_and_status(
    git_repo: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = git_repo
    monkeypatch.chdir(root)
    _ok("init", ".")
    capsys.readouterr()
    create(
        root,
        "PillDoc",
        {
            "id": "pill-demo",
            "title": "Demo pill",
            "status": "active",
            "summary": "s",
            "current_node": "",
            "history": [],
            "what": "Pill guidance",
            "why": "why",
            "when": "always",
            "where": "here",
            "how": "do it",
            "how_not": "do not",
            "tags": [],
            "pointers": [],
        },
    )
    create(
        root,
        "AtomDoc",
        {
            "id": "atom-demo",
            "title": "Demo atom",
            "five_wh_one_plus": "what",
            "answer": "Atom answer",
            "tags": ["system:deskops"],
        },
    )
    _ok(
        "add",
        "task",
        json.dumps(
            {
                "id": "task-demo",
                "title": "Demo task",
                "goal": "Ship it",
                "scope": "Only this",
                "task_type": "task.code",
                "done_when": "tests pass",
                "validation": ["python -m pytest -q tests/test_demo.py"],
                "pills": ["pill-demo"],
                "atoms": ["atom-demo"],
                "files": ["src/demo.py"],
            }
        ),
    )
    capsys.readouterr()
    _ok("bind", "pill", "task-demo", "pill-demo")
    capsys.readouterr()
    prepared = _json_out(capsys, "dispatch", "prepare", "executor", "--task", "task-demo")
    run_id = prepared["run"]
    folder = root / "runs" / "subagents" / run_id
    assert (folder / "run.md").is_file() and (folder / "prompt.md").is_file()
    assert (folder / "request.json").is_file()
    request = json.loads((folder / "request.json").read_text(encoding="utf-8"))
    assert request["task_id"] == "task-demo" and request["role"] == "executor"
    assert request["agent"] == prepared["agent"]
    assert request["branch"] == f"deskops/{prepared['agent']}"
    assert request["worktree"] == f".worktrees/{prepared['agent']}"
    assert request["validation"] == [["python", "-m", "pytest", "-q", "tests/test_demo.py"]]
    assert set(request["limits"]) == {"max_turns", "max_duration"}
    prompt = (folder / "prompt.md").read_text(encoding="utf-8")
    assert all(text in prompt for text in ("Demo task", "Pill guidance", "Atom answer", "src/demo.py"))
    assert "outcome: in_progress" in (folder / "run.md").read_text(encoding="utf-8")
    dirty_run = subprocess.run(
        ["git", "status", "--porcelain", "--", "runs/subagents"], cwd=root, capture_output=True, text=True
    ).stdout
    assert dirty_run.strip() == ""
    committed = subprocess.run(["git", "log", "-1", "--name-only"], cwd=root, capture_output=True, text=True).stdout
    assert f"runs/subagents/{run_id}/run.md" in committed

    pending = _json_out(capsys, "dispatch", "status", run_id)
    assert pending["outcome"] == "in_progress"
    (folder / "started.json").write_text(
        json.dumps(
            {
                "external_ref": "scion://agent/x",
                "dispatch_confirmed_at": "2026-01-01T00:00:00+00:00",
                "pane_id": "pane-1",
            }
        ),
        encoding="utf-8",
    )
    (folder / "result.json").write_text(
        json.dumps(
            {
                "outcome": "success",
                "ended_at": "2026-01-01T01:00:00+00:00",
                "limits_exceeded_reason": "",
                "branch_head": "abc123",
                "session_path": "runs/subagents/x/session.jsonl",
                "session_sha256": "deadbeef",
            }
        ),
        encoding="utf-8",
    )
    done = _json_out(capsys, "dispatch", "status", run_id)
    assert done["outcome"] == "success"
    doc = done["run_doc"]
    assert doc["external_ref"] == "scion://agent/x" and doc["herdr_pane_id"] == "pane-1"
    assert doc["dispatch_confirmed_at"] == "2026-01-01T00:00:00+00:00"
    assert doc["ended_at"] == "2026-01-01T01:00:00+00:00"
    assert doc["session_sha256"] == "deadbeef"
    assert done["result"]["branch_head"] == "abc123"


def test_dispatch_prepare_second_attempt_and_no_overwrite(
    git_repo: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = git_repo
    monkeypatch.chdir(root)
    _ok("init", ".")
    capsys.readouterr()
    _ok(
        "add",
        "task",
        json.dumps(
            {
                "id": "task-two",
                "title": "Two",
                "goal": "g",
                "scope": "s",
                "task_type": "task.docs",
                "validation": ["pytest"],
                "done_when": "done",
            }
        ),
    )
    capsys.readouterr()
    first = _json_out(capsys, "dispatch", "prepare", "executor", "--task", "task-two")
    second = _json_out(capsys, "dispatch", "prepare", "executor", "--task", "task-two")
    assert first["run"] != second["run"] and second["run"].endswith("-a2")
    assert second["agent"] == first["agent"]
    with pytest.raises(SystemExit) as done:
        build_app()(["dispatch", "prepare", "executor", "--task", "task-two"])
    assert done.value.code == 1
