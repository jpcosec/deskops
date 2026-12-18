"""deskops surfaces: one declaration of operations generates the CLI and the MCP.

The bases are loops over ``interface.__all__``: adding a function to a module is
enough to make it appear in both surfaces, without touching either base. The CLI
groups by noun with today's names; the MCP marks read-only tools as such and
leaves install-time operations (``init``) out.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import shutil
import subprocess
import sys
import types
from pathlib import Path

import pytest

from deskops.operations import interface
from deskops.surfaces.cli import build_app
from deskops.surfaces.mcp import build_mcp

INTERFACE_PATH = Path(interface.__file__)


@pytest.fixture(autouse=True)
def _home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    home = tmp_path / "home"
    home.mkdir(exist_ok=True)  # tests/conftest.py may have created it already
    monkeypatch.setenv("HOME", str(home))
    return home


def _tools(server) -> dict[str, object]:
    return {tool.name: tool for tool in asyncio.run(server.list_tools())}


def test_added_function_appears_in_cli_and_mcp_without_touching_the_bases(capsys: pytest.CaptureFixture[str]) -> None:
    """A new operation in a module shows up in the CLI and in ``list_tools`` by itself."""

    def ping_free(message: str = "hola") -> dict[str, str]:
        """Ping back."""
        return {"message": message}

    fake = types.ModuleType("fake_interface")
    fake.__all__ = ["ping_free"]  # type: ignore[attr-defined]
    fake.ping_free = ping_free  # type: ignore[attr-defined]

    with pytest.raises(SystemExit) as done:
        build_app(fake)(["ping", "free", "--message", "buenas"])
    assert done.value.code == 0
    assert "message: buenas" in capsys.readouterr().out

    tools = _tools(build_mcp(fake))
    assert set(tools) == {"ping_free"}
    assert tools["ping_free"].description == "Ping back."  # type: ignore[attr-defined]
    assert tools["ping_free"].annotations.read_only_hint is True  # type: ignore[attr-defined]


def test_mcp_exposes_the_domain_operations_and_marks_writes() -> None:
    tools = _tools(build_mcp())
    assert set(tools) == {
        "add_atom",
        "add_pill",
        "add_task",
        "advance_task",
        "atoms_citations",
        "atoms_create",
        "atoms_delete",
        "atoms_merge",
        "atoms_validate",
        "bind_pill",
        "closeout_commit",
        "closeout_defer",
        "closeout_resolved_by",
        "closeout_retire",
        "closeout_supersede",
        "closeout_verify",
        "dispatch_prepare",
        "dispatch_start",
        "dispatch_status",
        "answer",
        "ask",
        "brief",
        "origin",
        "add_tasks",
        "config_set",
        "pill_retire",
        "reconcile",
        "pr_check",
        "add_artifact",
        "artifact_ran",
        "config_unset",
        "config_localize",
        "comment_add",
        "comment_list",
        "comment_resolve",
        "decide",
        "desk_list",
        "doctor",
        "drawer_remove",
        "edit_document",
        "list_atoms",
        "list_tasks",
        "message_ack",
        "message_list",
        "message_read",
        "message_send",
        "next_task",
        "promote_inbox_to_drawer_task",
        "review_bundle",
        "review_dispose",
        "review_doc",
        "review_node",
        "review_preflight",
        "schema",
        "review_record",
        "review_status",
        "runs_list",
        "runs_register",
        "show_task",
        "status",
        "view",
        "view_flow",
    }
    assert "ui" not in tools  # serves the UI: CLI only
    assert "init" not in tools  # install-time: CLI only, by its own declaration
    for name in (
        "show_task",
        "list_atoms",
        "list_tasks",
        "next_task",
        "review_status",
        "atoms_validate",
        "message_list",
        "message_read",
        "runs_list",
        "view",
        "view_flow",
        "desk_list",
        "comment_list",
        "brief",
    ):
        assert tools[name].annotations.read_only_hint is True, name  # type: ignore[attr-defined]
    for name in (
        "add_task",
        "advance_task",
        "edit_document",
        "add_pill",
        "bind_pill",
        "closeout_commit",
        "closeout_verify",
        "review_preflight",
        "atoms_citations",
        "atoms_create",
        "atoms_delete",
        "atoms_merge",
        "drawer_remove",
        "message_ack",
        "message_send",
        "promote_inbox_to_drawer_task",
        "comment_add",
        "comment_resolve",
        "ask",
        "answer",
        "decide",
        "dispatch_prepare",
        "dispatch_start",
        "dispatch_status",
        "runs_register",
        "doctor",
    ):
        assert tools[name].annotations.read_only_hint is False, name  # type: ignore[attr-defined]


def test_interface_passes_sldb_plugins_lint() -> None:
    from sldb.api import lint_plugin_interface

    assert lint_plugin_interface(INTERFACE_PATH) == []
    sldb = shutil.which("sldb")
    if sldb is not None:
        result = subprocess.run(
            [sldb, "plugins", "lint", str(INTERFACE_PATH)], capture_output=True, text=True, check=False
        )
        assert result.returncode == 0, result.stdout + result.stderr


def test_cli_help_groups_by_noun_not_by_python_name(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit):
        build_app()(["--help"])
    out = capsys.readouterr().out
    for words in ("add", "advance", "init", "list", "next", "show"):
        assert words in out
    assert "add_task" not in out and "add-task" not in out


@pytest.fixture()
def desk_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "proj"
    root.mkdir()
    monkeypatch.chdir(root)
    return root


def _ok(app, *argv: str) -> None:
    with pytest.raises(SystemExit) as done:
        app(list(argv))
    assert done.value.code == 0


def _run(capsys: pytest.CaptureFixture[str], *argv: str) -> str:
    _ok(build_app(), *argv)
    return capsys.readouterr().out


def test_cli_add_show_list_next_and_advance(desk_root: Path, capsys: pytest.CaptureFixture[str]) -> None:
    app = build_app()
    _ok(app, "init", ".")
    capsys.readouterr()

    out = _run(
        capsys,
        "add",
        "task",
        "--title",
        "Fix thing",
        "--goal",
        "g",
        "--scope",
        "s",
        "--validation",
        "pytest",
        "--task-type",
        "task.aggregate",
    )
    assert "task-fix-thing" in out and "TaskAggregateDoc(" not in out  # render, not a repr
    task_path = desk_root / "desk/tasks/task-fix-thing.md"
    assert task_path.is_file()

    # The positional JSON form today's CLI accepts still works.
    _run(
        capsys,
        "add",
        "task",
        json.dumps({"title": "Json task", "goal": "g2", "scope": "s2", "task_type": "task.docs", "validation": ["v"]}),
    )
    assert (desk_root / "desk/tasks/task-json-task.md").is_file()

    out = _run(capsys, "show", "task", "task-fix-thing")
    assert "Fix thing" in out and "current_node: ritual-execution" in out

    out = _run(capsys, "list", "tasks", "--format", "json")
    listed = json.loads(out)
    ids = [task["id"] for task in listed["tasks"]] if isinstance(listed, dict) else [task["id"] for task in listed]
    assert ids == ["task-fix-thing", "task-json-task"]

    before = hashlib.sha256(task_path.read_bytes()).hexdigest()
    out = _run(capsys, "next", "task-fix-thing")
    assert "task-fix-thing" in out and "ritual-execution" in out
    assert hashlib.sha256(task_path.read_bytes()).hexdigest() == before

    # Blocked by the activation rule: stderr, exit 1, and the line that fixes it.
    with pytest.raises(SystemExit) as excinfo:
        app(["advance", "task", "task-json-task"])
    assert excinfo.value.code == 1
    err = capsys.readouterr().err
    assert "preflight" in err and "deskops: next task-json-task" in err

    # task.aggregate has no receipts to wait for: it advances, and goes back by hand.
    out = _run(capsys, "advance", "task", "task-fix-thing")
    assert "current_node: ritual-testing" in out
    assert "current_node: ritual-testing" in task_path.read_text(encoding="utf-8")

    with pytest.raises(SystemExit) as excinfo:
        app(["advance", "task", "task-fix-thing", "--back"])
    assert excinfo.value.code == 1
    assert "--back needs --reason" in capsys.readouterr().err

    out = _run(capsys, "advance", "task", "task-fix-thing", "--back", "--reason", "blocked: design decision")
    assert "current_node: ritual-execution" in out
    assert "task_returns_to_execution: blocked: design decision" in task_path.read_text(encoding="utf-8")


def test_cli_add_without_goal_is_a_domain_error(desk_root: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _ok(build_app(), "init", ".")
    capsys.readouterr()
    with pytest.raises(SystemExit) as excinfo:
        build_app()(["add", "task", "--title", "No goal", "--scope", "s"])
    assert excinfo.value.code == 1
    assert "goal" in capsys.readouterr().err
    assert not (desk_root / "desk/tasks/task-no-goal.md").exists()


def test_python_m_deskops_runs_the_generated_cli(tmp_path: Path) -> None:
    root = tmp_path / "via-module"
    root.mkdir()
    result = subprocess.run(
        [sys.executable, "-m", "deskops", "init", "."],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert (root / "desk/config.json").is_file()
