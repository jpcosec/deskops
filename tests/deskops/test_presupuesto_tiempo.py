"""closeout verify alerts on a run of the task that took longer than time_budget_minutes."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from deskops import create, init_desk
from deskops.operations import interface  # noqa: F401  loads closeout through interface (import cycle)
from deskops.operations.closeout import _time_budget_alerts

TASK = {
    "id": "task-obra",
    "title": "obra",
    "goal": "g",
    "scope": "s",
    "implementation_path": "i",
    "done_when": "d",
    "task_type": "task.docs",
    "validation": ["true"],
}


@pytest.fixture()
def desk(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    root = tmp_path / "proj"
    root.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=root, check=True, capture_output=True)
    init_desk(root)
    create(root, "TaskDocsDoc", TASK)
    run_dir = root / "runs" / "subagents" / "r1"
    run_dir.mkdir(parents=True)
    (run_dir / "result.json").write_text(json.dumps({"validation_seconds": 1200}), encoding="utf-8")
    create(
        root,
        "RunDoc",
        {
            "id": "run-r1",
            "title": "r1",
            "summary": "s",
            "task_id": "task-obra",
            "role_id": "executor",
            "kind": "claude",
            "run_dir": "runs/subagents/r1",
            "started_at": "2026-12-18T10:00:00+00:00",
            "ended_at": "2026-12-18T10:25:00+00:00",
            "outcome": "success",
        },
    )
    return root


def _budget(desk: Path, minutes: object) -> None:
    config = desk / "desk" / "config.json"
    data = json.loads(config.read_text(encoding="utf-8"))
    data["time_budget_minutes"] = minutes
    config.write_text(json.dumps(data), encoding="utf-8")


def test_a_run_over_budget_is_alerted_with_its_validation_share(desk: Path) -> None:
    _budget(desk, 10)
    assert _time_budget_alerts(desk, "task-obra") == [
        "run run-r1: 25 min, presupuesto 10 min (20 min en validación, 80%)"
    ]


def test_within_budget_or_without_the_key_there_is_no_alert(desk: Path) -> None:
    assert _time_budget_alerts(desk, "task-obra") == []
    _budget(desk, 30)
    assert _time_budget_alerts(desk, "task-obra") == []
