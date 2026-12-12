"""`deskops test targeted`: before CI, run only the tests of what changed.

The selection comes from `git diff <base>` plus `git status` (untracked
included), mapped to tests by the code->test edges from sldb's `code_facts`
(`attrs.imports`/`attrs.nested_imports`, relative imports resolved against
the importing module), by test-file naming and path mentions, by the task's declared files and
validation, and never silently for shared test configuration (conftest or
pytest config changes select the whole suite). The run leaves a JSON receipt
plus the pytest log; CI keeps running the full suite.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest


def _git(root: Path, *argv: str) -> None:
    subprocess.run(["git", *argv], cwd=root, check=True, capture_output=True, text=True)


@pytest.fixture
def sandbox(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    (root / "pkg").mkdir(parents=True)
    (root / "tests").mkdir()
    (root / "pkg" / "__init__.py").write_text("", encoding="utf-8")
    (root / "pkg" / "mod.py").write_text("VALUE = 1\n", encoding="utf-8")
    (root / "pkg" / "other.py").write_text("VALUE = 2\n", encoding="utf-8")
    (root / "pkg" / "orphan.py").write_text("VALUE = 3\n", encoding="utf-8")
    (root / "tests" / "test_mod.py").write_text(
        "from pkg.mod import VALUE\n\n\ndef test_mod() -> None:\n    assert VALUE == 1\n", encoding="utf-8"
    )
    (root / "tests" / "test_other.py").write_text(
        "import pkg.other\n\n\ndef test_other() -> None:\n    assert pkg.other.VALUE == 2\n", encoding="utf-8"
    )
    (root / "tests" / "test_refs.py").write_text(
        'GUIDE = "docs/guide.md"\n\n\ndef test_refs() -> None:\n    assert GUIDE.endswith("guide.md")\n',
        encoding="utf-8",
    )
    _git(root, "init", "-q")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "base")
    return root


def test_changed_module_selects_only_its_tests(sandbox: Path) -> None:
    from deskops.services.targeted_tests import changed_files, select_tests

    (sandbox / "pkg" / "mod.py").write_text("VALUE = 1  # changed\n", encoding="utf-8")

    changed = changed_files(sandbox, base="HEAD")
    assert changed == ["pkg/mod.py"]

    selection = select_tests(sandbox, changed)
    assert selection.selected == ["tests/test_mod.py"]
    assert selection.mapping == {"pkg/mod.py": ["tests/test_mod.py"]}
    assert selection.unmapped_code == []


def test_untracked_files_from_status_are_included(sandbox: Path) -> None:
    from deskops.services.targeted_tests import changed_files, select_tests

    (sandbox / "tests" / "test_new.py").write_text(
        "from pkg.mod import VALUE\n\n\ndef test_new() -> None:\n    assert VALUE == 1\n", encoding="utf-8"
    )

    changed = changed_files(sandbox, base="HEAD")
    assert changed == ["tests/test_new.py"]
    assert select_tests(sandbox, changed).selected == ["tests/test_new.py"]


def test_committed_change_against_base_is_included(sandbox: Path) -> None:
    from deskops.services.targeted_tests import changed_files, select_tests

    (sandbox / "pkg" / "other.py").write_text("VALUE = 2  # changed\n", encoding="utf-8")
    _git(sandbox, "add", "-A")
    _git(sandbox, "commit", "-qm", "change other")

    changed = changed_files(sandbox, base="HEAD~1")
    assert changed == ["pkg/other.py"]
    assert select_tests(sandbox, changed).selected == ["tests/test_other.py"]


def test_relative_and_nested_imports_cover_changed_modules(sandbox: Path) -> None:
    from sldb.code.runtime import available

    from deskops.services.targeted_tests import select_tests

    if not available():
        pytest.skip("sldb's [code] grammar (tree-sitter-python) is not installed: code_facts gives no imports")
    (sandbox / "tests" / "test_edges.py").write_text(
        "from ..pkg.mod import VALUE\n\n\n"
        "def _helper() -> int:\n    import pkg.other\n\n    return pkg.other.VALUE\n\n\n"
        "def test_edges() -> None:\n    assert VALUE == 1\n    assert _helper() == 2\n",
        encoding="utf-8",
    )

    selection = select_tests(sandbox, ["pkg/mod.py", "pkg/other.py"])
    # `test_edges` is named after neither module: only the imports can map it.
    assert "tests/test_edges.py" in selection.mapping["pkg/mod.py"]  # relative import resolved
    assert "tests/test_edges.py" in selection.mapping["pkg/other.py"]  # nested import


def test_path_mention_maps_a_non_code_change(sandbox: Path) -> None:
    from deskops.services.targeted_tests import select_tests

    selection = select_tests(sandbox, ["docs/guide.md"])
    assert selection.selected == ["tests/test_refs.py"]


def test_conftest_change_selects_the_whole_suite(sandbox: Path) -> None:
    from deskops.services.targeted_tests import select_tests

    (sandbox / "tests" / "conftest.py").write_text("", encoding="utf-8")
    selection = select_tests(sandbox, ["tests/conftest.py"])
    assert selection.selected == ["tests/test_mod.py", "tests/test_other.py", "tests/test_refs.py"]
    assert selection.full_selection


def test_code_without_covering_tests_is_unmapped(sandbox: Path) -> None:
    from deskops.services.targeted_tests import select_tests

    selection = select_tests(sandbox, ["pkg/orphan.py"])
    assert selection.selected == []
    assert selection.unmapped_code == ["pkg/orphan.py"]


def _task(root: Path) -> None:
    tasks = root / "desk" / "tasks"
    tasks.mkdir(parents=True)
    (tasks / "task-x.md").write_text(
        "---\nid: task-x\nfiles:\n  - pkg/mod.py\nvalidation:\n  - pytest -q tests/test_other.py\n---\n\n# Task X\n",
        encoding="utf-8",
    )


def test_task_files_and_validation_add_their_tests(sandbox: Path) -> None:
    from deskops.services.targeted_tests import select_tests

    _task(sandbox)
    selection = select_tests(sandbox, ["pkg/mod.py"], task_id="task-x")
    # pkg/mod.py covers test_mod; the validation of the task adds test_other.
    assert selection.selected == ["tests/test_mod.py", "tests/test_other.py"]
    assert selection.task_id == "task-x"


def test_run_leaves_a_receipt_with_only_the_mutated_module_tests(sandbox: Path) -> None:
    from deskops.services.targeted_tests import run_targeted_tests

    (sandbox / "pkg" / "mod.py").write_text("VALUE = 1  # changed\n", encoding="utf-8")

    receipt = run_targeted_tests(sandbox, base="HEAD", runner_python=sys.executable)
    assert receipt["outcome"] == "passed"
    assert receipt["exit_code"] == 0
    assert receipt["selected_tests"] == ["tests/test_mod.py"]
    assert receipt["changed_files"] == ["pkg/mod.py"]
    assert receipt["unmapped_code"] == []

    receipt_path = Path(receipt["receipt_path"])
    assert receipt_path.is_file()
    assert json.loads(receipt_path.read_text(encoding="utf-8")) == receipt
    log = receipt_path.parent / "validation.log"
    assert log.is_file()
    assert "1 passed" in log.read_text(encoding="utf-8")


def test_run_with_failing_selected_test_records_the_failure(sandbox: Path) -> None:
    from deskops.services.targeted_tests import run_targeted_tests

    (sandbox / "pkg" / "mod.py").write_text("VALUE = 99\n", encoding="utf-8")

    receipt = run_targeted_tests(sandbox, base="HEAD", runner_python=sys.executable)
    assert receipt["outcome"] == "failed"
    assert receipt["exit_code"] != 0
    assert receipt["selected_tests"] == ["tests/test_mod.py"]


def test_dry_run_selects_without_running_pytest(sandbox: Path) -> None:
    from deskops.services.targeted_tests import run_targeted_tests

    (sandbox / "pkg" / "mod.py").write_text("VALUE = 1  # changed\n", encoding="utf-8")

    receipt = run_targeted_tests(sandbox, base="HEAD", dry_run=True)
    assert receipt["outcome"] == "dry_run"
    assert receipt["exit_code"] == 0
    assert receipt["command"] == []
    assert receipt["selected_tests"] == ["tests/test_mod.py"]
    assert Path(receipt["receipt_path"]).is_file()


def test_cli_runs_targeted_tests_and_prints_the_receipt(sandbox: Path, capsys: pytest.CaptureFixture[str]) -> None:
    from deskops.cli.main import main

    (sandbox / "pkg" / "mod.py").write_text("VALUE = 1  # changed\n", encoding="utf-8")
    capsys.readouterr()

    code = main(
        [
            "test",
            "targeted",
            "--root",
            str(sandbox),
            "--base",
            "HEAD",
            "--python",
            sys.executable,
            "--format",
            "json",
        ]
    )
    payload = json.loads(capsys.readouterr().out)
    assert code == 0
    assert payload["outcome"] == "passed"
    assert payload["selected_tests"] == ["tests/test_mod.py"]
    assert Path(payload["receipt_path"]).is_file()


def test_cli_unmapped_code_exits_nonzero(sandbox: Path, capsys: pytest.CaptureFixture[str]) -> None:
    from deskops.cli.main import main

    (sandbox / "pkg" / "orphan.py").write_text("VALUE = 3  # changed\n", encoding="utf-8")
    capsys.readouterr()

    code = main(
        [
            "test",
            "targeted",
            "--root",
            str(sandbox),
            "--base",
            "HEAD",
            "--python",
            sys.executable,
            "--format",
            "json",
        ]
    )
    payload = json.loads(capsys.readouterr().out)
    assert code == 3
    assert payload["unmapped_code"] == ["pkg/orphan.py"]
