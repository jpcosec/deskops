"""`deskops runs register/list`: una corrida lanzada fuera de dispatch (herdr, tmux, a mano)
queda en el índice versionado `runs/subagents/index.jsonl` junto a las de dispatch, con su host,
y el índice se lee desde otro checkout sin la máquina de origen."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from deskops.surfaces.cli.main import main
from deskops.surfaces.view.desk_agents import agents_view


def _root(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    (root / "desk" / "tasks").mkdir(parents=True)
    (root / "desk" / "tasks" / "task-x.md").write_text("---\nid: task-x\n---\n\n# Task X\n", encoding="utf-8")
    (root / "desk" / "tasks" / "Board.md").write_text(
        "---\nid: board-001\nscope: desk\ntasks:\n- desk/tasks/task-x.md\npills: []\nrituals: []\n---\n\n# Board\n",
        encoding="utf-8",
    )
    return root


def _index_entries(root: Path) -> list[dict]:
    index = root / "runs" / "subagents" / "index.jsonl"
    return [json.loads(line) for line in index.read_text(encoding="utf-8").splitlines() if line.strip()]


def _cli_json(capsys: pytest.CaptureFixture[str], *argv: str) -> dict:
    capsys.readouterr()
    assert main(list(argv)) == 0
    return json.loads(capsys.readouterr().out)


def test_register_and_list(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    root = _root(tmp_path)
    run_dir = root / "runs" / "subagents" / "tmux-task-x"
    run_dir.mkdir(parents=True)

    registered = _cli_json(
        capsys,
        "runs",
        "register",
        "--task",
        "task-x",
        "--run-dir",
        "runs/subagents/tmux-task-x",
        "--mode",
        "tmux",
        "--host",
        "robocop2",
        "--started-at",
        "2026-12-01T10:00:00+00:00",
        "--root",
        str(root),
        "--format",
        "json",
    )
    entry = registered["run"]
    assert entry["task_id"] == "task-x"
    assert entry["run_dir"] == "runs/subagents/tmux-task-x"
    assert entry["host"] == "robocop2"
    assert entry["mode"] == "tmux"
    assert entry["outcome"] == "in_progress"
    assert entry["started_at"] == "2026-12-01T10:00:00+00:00"
    assert _index_entries(root) == [entry]

    # Visible en el listado (filtrado por host) y en la vista agents del mismo checkout.
    listed = _cli_json(capsys, "runs", "list", "--host", "robocop2", "--root", str(root), "--format", "json")
    assert [run["run_id"] for run in listed["runs"]] == [entry["run_id"]]
    assert (
        _cli_json(capsys, "runs", "list", "--host", "otra-maquina", "--root", str(root), "--format", "json")["runs"]
        == []
    )

    agents = agents_view(root, workers_provider=lambda: [])
    [run] = agents["runs"]
    assert run["task_id"] == "task-x" and run["host"] == "robocop2" and run["outcome"] == "in_progress"

    # Otro checkout: basta el index.jsonl versionado, sin la máquina de origen ni su run dir.
    other = tmp_path / "other-checkout"
    (other / "runs" / "subagents").mkdir(parents=True)
    shutil.copy(root / "runs" / "subagents" / "index.jsonl", other / "runs" / "subagents" / "index.jsonl")
    listed_other = _cli_json(capsys, "runs", "list", "--root", str(other), "--format", "json")
    assert listed_other["runs"][0]["host"] == "robocop2"
    assert listed_other["runs"][0]["task_id"] == "task-x"


def test_register_defaults_create_run_dir_and_refuse_duplicates(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _root(tmp_path)
    registered = _cli_json(
        capsys,
        "runs",
        "register",
        "--task",
        "task-x",
        "--host",
        "mepu",
        "--root",
        str(root),
        "--format",
        "json",
    )
    entry = registered["run"]
    assert entry["run_dir"].startswith("runs/subagents/")
    assert (root / entry["run_dir"]).is_dir()
    assert entry["mode"] == "external"
    assert entry["started_at"]  # timestamp present by default

    assert (
        main(
            [
                "runs",
                "register",
                "--task",
                "task-x",
                "--run-dir",
                entry["run_dir"],
                "--run-id",
                entry["run_id"],
                "--host",
                "mepu",
                "--root",
                str(root),
            ]
        )
        != 0
    )
    assert _index_entries(root) == [entry]


def test_register_refuses_unknown_task_and_run_dir_outside_subagents(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _root(tmp_path)
    assert main(["runs", "register", "--task", "task-nope", "--root", str(root)]) != 0
    assert (
        main(
            [
                "runs",
                "register",
                "--task",
                "task-x",
                "--run-dir",
                "runs/elsewhere/x",
                "--root",
                str(root),
            ]
        )
        != 0
    )
    assert not (root / "runs" / "subagents" / "index.jsonl").exists()
