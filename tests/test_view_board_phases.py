"""`deskops view board` lists the Board's DAG phases with each task's state and whether
the phase is complete, in text and in json (task-deskops-view-board-muestra-las-fases...)."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from deskops.cli.commands.view import board_view
from deskops.cli.commands.view import project
from deskops.cli.commands.view import run_view
from deskops.cli.main import main
from tests.view_desk import build_view_desk


def _declare_phases(root: Path, phases: list[dict]) -> None:
    assert main(["edit", "board", "Board", "phases", json.dumps(phases), "--root", str(root)]) == 0


@pytest.fixture
def desk(lifecycle_desk: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> dict[str, str]:
    ids = build_view_desk(lifecycle_desk, monkeypatch)
    capsys.readouterr()
    return {"root": str(lifecycle_desk), **ids}


def test_board_view_lists_both_phases_with_task_states_in_json_and_text(
    desk: dict, capsys: pytest.CaptureFixture[str]
) -> None:
    root = Path(desk["root"])
    _declare_phases(
        root,
        [
            {
                "id": "fase-1",
                "tasks": [desk["execution"], f"desk/tasks/{desk['testing']}.md"],
                "integration": {"validation": ["pytest -q"], "closing_commit": "close fase-1"},
            },
            {"id": "fase-2", "tasks": [desk["closeout"]]},
        ],
    )
    capsys.readouterr()

    view = board_view(root)
    assert [phase["id"] for phase in view["phases"]] == ["fase-1", "fase-2"]
    fase1, fase2 = view["phases"]
    assert [(task["id"], task["status"], task["current_node"]) for task in fase1["tasks"]] == [
        (desk["execution"], "draft", "ritual-execution"),
        (desk["testing"], "active", "ritual-testing"),
    ]
    assert fase1["integration"] == {"validation": ["pytest -q"], "closing_commit": "close fase-1"}
    assert fase1["complete"] is False
    assert [(task["id"], task["current_node"]) for task in fase2["tasks"]] == [(desk["closeout"], "ritual-closeout")]
    assert fase2["complete"] is False

    assert main(["view", "board", "--root", str(root)]) == 0
    text = capsys.readouterr().out
    assert "phase fase-1 incomplete" in text
    assert "phase fase-2 incomplete" in text
    assert f"  {desk['execution']} [draft] ritual-execution" in text
    assert f"  {desk['closeout']} [" in text and "ritual-closeout - View golden closeout" in text

    assert main(["view", "board", "--root", str(root), "--format", "json"]) == 0
    assert json.loads(capsys.readouterr().out)["phases"] == view["phases"]


def test_a_phase_is_complete_only_when_every_task_is_complete(desk: dict) -> None:
    root = Path(desk["root"])
    _declare_phases(
        root,
        [
            {"id": "fase-1", "tasks": [desk["execution"]], "integration": {"validation": []}},
            {"id": "fase-2", "tasks": [desk["testing"], desk["closeout"]]},
        ],
    )
    result = copy.deepcopy(run_view(root, "board"))
    for group in result["sections"]["tasks"]["groups"]:
        for row in group["rows"]:
            if row["fields"].get("id") == desk["execution"]:
                row["fields"]["status"] = "closed"
                row["fields"]["current_node"] = "complete"

    view = project("board", result, root)
    fase1, fase2 = view["phases"]
    assert fase1["tasks"][0]["complete"] is True
    assert fase1["complete"] is True
    assert [task["complete"] for task in fase2["tasks"]] == [False, False]
    assert fase2["complete"] is False
    assert fase2["integration"] == {"validation": [], "closing_commit": None}


def test_a_phase_task_that_does_not_resolve_is_shown_and_reported(
    desk: dict, capsys: pytest.CaptureFixture[str]
) -> None:
    root = Path(desk["root"])
    _declare_phases(root, [{"id": "fase-x", "tasks": ["task-does-not-exist"]}])
    capsys.readouterr()

    view = board_view(root)
    [fase] = view["phases"]
    assert fase["tasks"] == [
        {"id": "task-does-not-exist", "title": "", "status": "", "current_node": "", "complete": False}
    ]
    assert fase["complete"] is False
    assert any(
        item["reference"] == "task-does-not-exist" and "phase" in item["cause"].lower() for item in view["errors"]
    )
