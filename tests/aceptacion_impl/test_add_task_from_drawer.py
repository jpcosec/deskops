"""`add task --from-drawer` (y las formas payload/YAML): la tarea guarda de qué ítem salió."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from conftest import CLI, Desk


def _cli(root: Path, *argv: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([*CLI, *argv], cwd=root, capture_output=True, text=True)


def _write(root: Path, relative_path: str, content: str) -> Path:
    path = root / relative_path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


def _from_drawer(task_path: Path) -> str:
    """The drawer path the task records, without the ``@<sha>`` of its git pointer."""
    match = re.search(r"^from_drawer: (.+)$", task_path.read_text(encoding="utf-8"), re.MULTILINE)
    assert match, f"no from_drawer field in {task_path}"
    return match.group(1).strip().split("@", 1)[0]


def _commit(root: Path, relative_path: str) -> None:
    """A drawer item is committed before a task is authored from it (the task points at that commit)."""
    for argv in (["add", relative_path], ["-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "-m", "drawer"]):
        subprocess.run(["git", *argv], cwd=root, check=True, capture_output=True)


def test_payload_and_flag_resolve_the_same_drawer_path(desk: Desk) -> None:
    root = desk.root
    for item in ("x", "y", "z"):
        _write(root, f"desk/drawer/tasks/task-rw-f0-{item}.md", f"# Drawer candidate {item}\n")
        _commit(root, f"desk/drawer/tasks/task-rw-f0-{item}.md")

    flag = _cli(
        root,
        "add",
        "task",
        "--title",
        "Flag drawer",
        "--task-type",
        "task.docs",
        "--from-drawer",
        "rw-f0-x",
    )
    assert flag.returncode == 0, flag.stderr or flag.stdout

    yaml_payload = _write(
        root,
        "yaml-payload.yml",
        "title: YAML drawer\ntask_type: task.docs\nid: task-yaml-drawer\nfrom_drawer: rw-f0-y\n",
    )
    yaml_arg = _cli(root, "add", "task", "--from-yaml", str(yaml_payload))
    assert yaml_arg.returncode == 0, yaml_arg.stderr or yaml_arg.stdout

    inline = _cli(
        root,
        "add",
        "task",
        json.dumps(
            {"title": "JSON drawer", "task_type": "task.docs", "id": "task-json-drawer", "from_drawer": "rw-f0-z"}
        ),
    )
    assert inline.returncode == 0, inline.stderr or inline.stdout

    paths = [
        root / "desk" / "tasks" / "task-flag-drawer.md",
        root / "desk" / "tasks" / "task-yaml-drawer.md",
        root / "desk" / "tasks" / "task-json-drawer.md",
    ]
    assert [_from_drawer(path) for path in paths] == [
        f"desk/drawer/tasks/task-rw-f0-{item}.md" for item in ("x", "y", "z")
    ]


def test_unknown_drawer_selector_in_json_payload_fails(desk: Desk) -> None:
    root = desk.root
    _write(root, "desk/drawer/tasks/task-rw-f0-x.md", "# Drawer candidate\n")
    before = sorted(path.name for path in (root / "desk" / "tasks").glob("*.md"))

    result = _cli(
        root,
        "add",
        "task",
        json.dumps(
            {
                "title": "Unknown drawer",
                "task_type": "task.docs",
                "id": "task-unknown-drawer",
                "from_drawer": "no-such-stem",
            }
        ),
    )

    assert result.returncode == 1
    assert "Error:" in result.stdout
    after = sorted(path.name for path in (root / "desk" / "tasks").glob("*.md"))
    assert after == before


def test_ambiguous_drawer_selector_in_json_payload_fails(desk: Desk) -> None:
    root = desk.root
    _write(root, "desk/drawer/tasks/task-rw-f0-x.md", "# Drawer candidate X\n")
    _write(root, "desk/drawer/tasks/task-rw-f0-y.md", "# Drawer candidate Y\n")
    before = sorted(path.name for path in (root / "desk" / "tasks").glob("*.md"))

    result = _cli(
        root,
        "add",
        "task",
        json.dumps(
            {
                "title": "Ambiguous drawer",
                "task_type": "task.docs",
                "id": "task-ambiguous-drawer",
                "from_drawer": "rw-f0",
            }
        ),
    )

    assert result.returncode == 1
    assert "Ambiguous drawer selector" in result.stdout
    after = sorted(path.name for path in (root / "desk" / "tasks").glob("*.md"))
    assert after == before


def test_a_drawer_plan_path_is_a_drawer_selector(desk: Desk) -> None:
    """Un plan del cajón (desk/drawer/plans/<x>/README.md) se nombra por su ruta."""
    root = desk.root
    _write(root, "desk/drawer/plans/un-plan/README.md", "# Un plan\n")
    _commit(root, "desk/drawer/plans/un-plan/README.md")
    result = _cli(
        root,
        "add",
        "task",
        "--title",
        "Desde un plan",
        "--task-type",
        "task.docs",
        "--from-drawer",
        "desk/drawer/plans/un-plan/README.md",
    )
    assert result.returncode == 0, result.stderr or result.stdout
    task = next((root / "desk" / "tasks").glob("task-desde-un-plan*.md"))
    assert _from_drawer(task) == "desk/drawer/plans/un-plan/README.md"
    outside = _cli(root, "add", "task", "--title", "Fuera", "--task-type", "task.docs", "--from-drawer", "README.md")
    assert outside.returncode != 0
