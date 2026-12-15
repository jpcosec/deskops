"""Closeout evidence is the task type's, and closeout checks exactly that (CC33b).

The kinds come from the type's closeout RuleDoc; ``closeout_evidence`` only adds
kinds, and an added kind only alerts when it fails (DA5). ``closeout verify`` writes the
evidence receipts and ``closeout commit`` evaluates the type's closeout rule on them. Four
classes of task (code, docs, spec/design, external), the task without a type gated as code,
the never-silent .py alert, the 'esta tarea declaró X; encontré Y' line, and the add-task
failure without a declaration.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml
from closeout_desk import git as _git
from closeout_desk import store_repo, track_task
from closeout_desk import write as _write
from closeout_desk import write_board as _write_board

from tests.cli_in_process import deskops as deskops_in_process

CLI = [sys.executable, "-m", "deskops"]
TASK_ID = "task-x"
TASK_REL = f"desk/tasks/{TASK_ID}.md"
URL = "https://linear.app/example/issue/LIN-1"
IMPLICIT_RULE = (
    Path(__file__).resolve().parents[2] / "deskops" / "data" / "rules" / "rule-closeout-alert-implicit-code.md"
)


@pytest.fixture
def repo(lifecycle_desk: Path) -> Path:
    return store_repo(lifecycle_desk)


def _write_declared_task(
    root: Path,
    *,
    task_type: str | None,
    references: list[str],
    files: list[str],
    evidence: list[str] | None = None,
) -> None:
    """A routed, committed, tracked task; ``task_type=None`` writes a task that predates types."""
    payload: dict = {
        "id": TASK_ID,
        # El estado coherente tras tomar task_hands_to_closeout: desde ahí evalúa el cierre.
        "status": "ready_for_closeout",
        "current_node": "ritual-closeout",
        "history": ["task_hands_to_testing", "task_hands_to_closeout"],
        "references": references,
        "depends_on": [],
        "pills": [],
        "files": files,
        "tags": [],
    }
    if task_type is not None:
        payload["task_type"] = task_type
    if evidence is not None:
        payload["closeout_evidence"] = evidence
    _write(
        root / TASK_REL,
        "---\n" + yaml.safe_dump(payload, sort_keys=False) + "---\n\n# Task X\n\n"
        "## Rationale\n\nNot provided.\n\n## Goal\n\nClose.\n\n## Scope\n\nScoped.\n\n"
        "## Implementation Path\n\nDo it.\n\n## Validation\n\n- pytest\n\n## Done When\n\nClosed.\n",
    )
    _write_board(root, TASK_ID)
    track_task(root, TASK_ID)
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "route task")


def _cli(root: Path, *argv: str) -> subprocess.CompletedProcess[str]:
    return deskops_in_process(root, *argv, "--root", str(root))


def _verify(root: Path) -> tuple[dict, subprocess.CompletedProcess[str]]:
    result = _cli(root, "closeout", "verify", "--task", TASK_ID)
    assert result.stdout.strip(), result.stderr
    return json.loads(result.stdout), result


def _commit_no_run(root: Path, *paths: str) -> subprocess.CompletedProcess[str]:
    argv = ["closeout", "commit", "--task", TASK_ID, "--no-run", "--reason", "closed by the supervisor"]
    if paths:
        argv += ["--paths", *paths]
    return _cli(root, *argv)


# ---------------------------------------------------------------- external
def test_external_task_with_a_url_closes_with_no_run(repo: Path) -> None:
    root = repo
    _write_declared_task(root, task_type="task.external", references=[URL], files=[])

    report, result = _verify(root)
    assert report["ok"], report
    assert report["declared"] == ["external"]
    assert report["found"] == ["external"]
    assert set(report["gates"]) == {"external"}
    assert report["alerts"] == []
    assert "Closeout gate: esta tarea declaró external; encontré external" in result.stderr

    closed = _commit_no_run(root, TASK_REL)
    assert closed.returncode == 0, closed.stdout + closed.stderr
    assert "esta tarea declaró external; encontré external" in closed.stdout
    assert not (root / TASK_REL).exists()
    message = _git(root, "log", "-1", "--format=%B")
    assert f"Task-Id: {TASK_ID}" in message and "Closeout-Mode: manual" in message


def test_external_task_without_a_url_stays_blocked(repo: Path) -> None:
    root = repo
    _write_declared_task(root, task_type="task.external", references=["not a url"], files=[])
    before = _git(root, "rev-parse", "HEAD")

    report, _ = _verify(root)
    assert not report["ok"]
    assert report["found"] == []
    assert report["summary"] == "esta tarea declaró external; encontré nada"
    assert [item["code"] for item in report["findings"]] == ["missing_external_evidence"]

    closed = _commit_no_run(root, TASK_REL)
    assert closed.returncode == 1
    assert "esta tarea declaró external; encontré nada" in closed.stdout
    assert "[rules/rule-closeout-task-external]" in closed.stdout and 'fact = "external"' in closed.stdout
    assert _git(root, "rev-parse", "HEAD") == before
    assert (root / TASK_REL).exists()


# ---------------------------------------------------------------- code
def test_code_task_without_tests_stays_blocked(repo: Path) -> None:
    root = repo
    _write(root / "feature.py", "x = 1\n")
    commit = _git(root, "rev-parse", "HEAD")
    _write_declared_task(root, task_type="task.code", references=[commit], files=["feature.py"])
    before = _git(root, "rev-parse", "HEAD")

    report, _ = _verify(root)
    assert not report["ok"]
    assert report["declared"] == ["tests", "commit", "atom", "materialization"]
    assert "tests" not in report["found"] and "commit" in report["found"]
    assert not report["gates"]["tests"]["ok"]
    assert "missing_tests_evidence" in {item["code"] for item in report["findings"]}
    assert "esta tarea declaró tests, commit, atom|materialization; encontré " in report["summary"]

    closed = _commit_no_run(root, "feature.py", TASK_REL)
    assert closed.returncode == 1
    assert "[rules/rule-closeout-task-code]" in closed.stdout and 'fact = "tests"' in closed.stdout
    assert "esta tarea declaró tests, commit, atom|materialization" in closed.stdout
    assert _git(root, "rev-parse", "HEAD") == before


def test_code_task_with_its_evidence_closes(repo: Path) -> None:
    root = repo
    (root / "tests").mkdir(exist_ok=True)
    shutil.copyfile(__file__, root / "tests" / Path(__file__).name)
    _write(root / "feature.py", "x = 1\n")
    _git(root, "add", "tests", "feature.py")
    _git(root, "commit", "-q", "-m", "feature")
    refs = [f"tests/{Path(__file__).name}", _git(root, "rev-parse", "HEAD")]
    _write_declared_task(root, task_type="task.code", references=refs, files=["feature.py"])

    report, _ = _verify(root)
    assert report["ok"], report
    assert report["found"] == ["tests", "atom|materialization (exento: sin atoms locales)", "commit"]
    assert report["alerts"] == []

    closed = _commit_no_run(root, TASK_REL)
    assert closed.returncode == 0, closed.stdout + closed.stderr
    assert "esta tarea declaró tests, commit, atom|materialization; encontré tests" in closed.stdout


@pytest.mark.skipif(shutil.which("uv") is None, reason="closeout verify needs uv to run a cited test")
def test_code_task_citing_a_subproject_test_runs_with_the_subproject_environment(repo: Path) -> None:
    """A cited test that imports a dependency only the subproject containing it declares
    (hypothesis, in its dev group) passes: verify runs it with that subproject's
    environment (``uv run --project <subproject>``), not with this interpreter's."""
    root = repo
    sub = root / "sub"
    _write(
        sub / "pyproject.toml",
        '[project]\nname = "subpkg"\nversion = "0.1.0"\nrequires-python = ">=3.12"\ndependencies = []\n\n'
        '[dependency-groups]\ndev = ["pytest", "hypothesis"]\n\n'
        '[build-system]\nrequires = ["hatchling"]\nbuild-backend = "hatchling.build"\n\n'
        '[tool.hatch.build.targets.wheel]\npackages = ["subpkg"]\n',
    )
    _write(sub / "subpkg" / "__init__.py", "")
    _write(
        sub / "tests" / "test_env.py",
        "def test_env_is_available() -> None:\n"
        "    import hypothesis\n"
        "    from hypothesis import given, strategies as st\n\n"
        "    @given(st.integers())\n"
        "    def check(n: int) -> None:\n"
        "        assert isinstance(n, int)\n\n"
        "    check()\n"
        "    assert hypothesis.__version__\n",
    )
    _write(root / "feature.py", "x = 1\n")
    _git(root, "add", "sub", "feature.py")
    _git(root, "commit", "-q", "-m", "subproject")
    refs = ["sub/tests/test_env.py", _git(root, "rev-parse", "HEAD")]
    _write_declared_task(root, task_type="task.code", references=refs, files=["feature.py"])

    report, _ = _verify(root)
    assert report["ok"], report
    assert "tests" in report["found"]
    assert report["gates"]["tests"]["evidence"] == ["sub/tests/test_env.py"]


class _RecordingRunner:
    """``ProcessRunner`` stub: records each call and returns a canned result."""

    def __init__(self, result) -> None:
        self._result = result
        self.calls: list[dict] = []

    def run(self, argv, *, cwd=None, input=None, stdin_devnull=False, timeout=None, env=None):
        self.calls.append(
            {"argv": argv, "cwd": cwd, "stdin_devnull": stdin_devnull, "timeout": timeout, "env": env}
        )
        return self._result


def _closure_with_runner(tmp_path: Path, runner) -> object:
    from deskops.core.closure import ClosureService
    from deskops.operations import DeskopsOperations

    return ClosureService(tmp_path, DeskopsOperations(tmp_path), runner=runner)


def test_verify_inside_a_cited_test_run_does_not_rerun_cited_tests(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """A verify spawned by a cited test must not run the cited tests again.

    Regression test for the materialization closeout hang: the sandbox task
    cited a copy of the very test module running it, ``closeout verify`` ran
    that copy with pytest, and its closeout tests spawned ``closeout verify``
    again -- unbounded recursion (pytest -> verify -> pytest -> verify ...),
    each level with its own fresh timeout, so verify never returned. The
    cited-test run now carries ``CITED_TEST_RUN_ENV``; a nested verify sees
    it, keeps the existence evidence and launches nothing."""
    from deskops.core.closure import CITED_TEST_RUN_ENV
    from deskops.core.effects import ProcessResult

    monkeypatch.setenv(CITED_TEST_RUN_ENV, "1")
    runner = _RecordingRunner(ProcessResult(1, "failed", ""))
    service = _closure_with_runner(tmp_path, runner)

    assert service._failed_test_evidence(["tests/test_evidence.py"]) == (set(), [])  # type: ignore[attr-defined]
    assert runner.calls == []


def test_cited_test_run_carries_the_recursion_guard_and_times_out_with_a_clear_finding(tmp_path: Path) -> None:
    """The cited-test run gets the guard env and a bounded timeout; a timeout is
    reported as ``tests_timeout`` (naming the timeout) instead of hanging."""
    from deskops.core.closure import CITED_TEST_RUN_ENV, CITED_TEST_TIMEOUT_SECONDS
    from deskops.core.effects import ProcessResult

    runner = _RecordingRunner(ProcessResult(None, "", "", timed_out=True))
    service = _closure_with_runner(tmp_path, runner)

    failed_refs, findings = service._failed_test_evidence(["tests/test_evidence.py"])  # type: ignore[attr-defined]

    assert failed_refs == set()
    assert findings == [
        {
            "code": "tests_timeout",
            "message": f"Cited test run timed out after {CITED_TEST_TIMEOUT_SECONDS}s: "
            "tests/test_evidence.py (tests/test_evidence.py)",
        }
    ]
    assert len(runner.calls) == 1
    assert runner.calls[0]["timeout"] == CITED_TEST_TIMEOUT_SECONDS
    assert runner.calls[0]["env"][CITED_TEST_RUN_ENV] == "1"


def test_python_changes_without_declared_tests_alert_but_do_not_block(repo: Path) -> None:
    root = repo
    _write_declared_task(root, task_type="task.external", references=[URL], files=["feature.py"])

    report, result = _verify(root)
    assert report["ok"], report
    assert set(report["gates"]) == {"external"}
    assert [alert["code"] for alert in report["alerts"]] == ["python_changes_without_declared_tests"]
    assert "feature.py" in report["alerts"][0]["message"]
    assert "ALERTA python_changes_without_declared_tests" in result.stderr

    _write(root / "feature.py", "x = 1\n")
    closed = _commit_no_run(root, "feature.py", TASK_REL)
    assert closed.returncode == 0, closed.stdout + closed.stderr
    assert "ALERTA python_changes_without_declared_tests" in closed.stdout


def test_task_without_a_type_is_gated_as_code_and_the_implicit_rule_names_it(repo: Path) -> None:
    from sldb.api import where_matches

    from deskops.core import doc_access
    from deskops.core.models import TaskDoc

    root = repo
    _write_declared_task(root, task_type=None, references=[], files=["seed.txt"])

    report, _ = _verify(root)
    assert not report["ok"]
    assert report["implicit_code"] is True
    assert report["declared"] == ["tests", "commit", "atom", "materialization"]
    assert "missing_tests_evidence" in {item["code"] for item in report["findings"]}
    # The alert is the on_write rule rule-closeout-alert-implicit-code, not a verify alert.
    assert "closeout_evidence_not_declared" not in {alert["code"] for alert in report["alerts"]}
    condition = yaml.safe_load(IMPLICIT_RULE.read_text(encoding="utf-8").split("---", 2)[1])["condition"]
    assert not where_matches(condition, doc_access.read_doc(root / TASK_REL, TaskDoc))


# ---------------------------------------------------------------- docs, spec, design
@pytest.mark.parametrize("suffix", ["docs", "spec", "design"])
def test_document_class_task_closes_with_commit_and_document(repo: Path, suffix: str) -> None:
    root = repo
    _write(root / "docs" / f"{suffix}.md", f"# {suffix}\n")
    _git(root, "add", "docs")
    _git(root, "commit", "-q", "-m", suffix)
    refs = [_git(root, "rev-parse", "HEAD"), f"docs/{suffix}.md"]
    _write_declared_task(root, task_type="task.docs", references=refs, files=[f"docs/{suffix}.md"])

    report, _ = _verify(root)
    assert report["ok"], report
    assert set(report["gates"]) == {"commit", "document"}
    assert report["found"] == ["commit", "document"]
    assert report["alerts"] == []

    closed = _commit_no_run(root, TASK_REL)
    assert closed.returncode == 0, closed.stdout + closed.stderr
    assert "esta tarea declaró commit, document; encontré commit, document" in closed.stdout


def test_document_task_without_a_document_stays_blocked(repo: Path) -> None:
    root = repo
    commit = _git(root, "rev-parse", "HEAD")
    # A test source and a missing path are not documents.
    _write(root / "tests" / "test_a.py", "")
    _write_declared_task(
        root, task_type="task.docs", references=[commit, "tests/test_a.py", "docs/missing.md"], files=[]
    )

    report, _ = _verify(root)
    assert not report["ok"]
    assert report["found"] == ["commit"]
    assert [item["code"] for item in report["findings"]] == ["missing_document_evidence"]


def test_an_added_kind_outside_the_vocabulary_is_an_alert(repo: Path) -> None:
    root = repo
    _write_declared_task(root, task_type="task.external", references=[URL], files=[], evidence=["external", "vibes"])

    report, _ = _verify(root)
    assert report["ok"], report
    assert "unknown_closeout_evidence" in {alert["code"] for alert in report["alerts"]}
    assert report["findings"] == []


# ---------------------------------------------------------------- add task
@pytest.fixture
def desk_repo(lifecycle_desk: Path) -> Path:
    return lifecycle_desk


def _declared(root: Path, task_id: str) -> list[str]:
    frontmatter = (root / "desk" / "tasks" / f"{task_id}.md").read_text(encoding="utf-8").split("---", 2)[1]
    return yaml.safe_load(frontmatter).get("closeout_evidence") or []


def test_add_task_without_evidence_nor_task_type_defaults_to_code(desk_repo: Path) -> None:
    result = _cli(desk_repo, "add", "task", "--title", "Undeclared")
    assert result.returncode == 0
    assert "defaulting to task.code" in result.stdout
    assert _declared(desk_repo, "task-undeclared") == []


def test_add_task_with_an_unknown_task_type_fails_listing_types(desk_repo: Path) -> None:
    result = _cli(desk_repo, "add", "task", "--title", "Odd", "--task-type", "reflection")
    assert result.returncode == 1
    assert "'reflection' is not a registered task type" in result.stdout
    assert "task.code" in result.stdout


def test_add_task_rejects_evidence_outside_the_vocabulary(desk_repo: Path) -> None:
    result = _cli(desk_repo, "add", "task", "--title", "Bad", "--evidence", "vibes")
    assert result.returncode == 1
    assert "Unknown closeout evidence 'vibes'" in result.stdout


@pytest.mark.parametrize(
    "task_type,slug",
    [
        ("task.code", "task-typed-task-code"),
        ("task.docs", "task-typed-task-docs"),
        ("task.external", "task-typed-task-external"),
    ],
)
def test_add_task_type_leaves_closeout_evidence_to_the_type(desk_repo: Path, task_type: str, slug: str) -> None:
    result = _cli(desk_repo, "add", "task", "--title", f"Typed {task_type}", "--task-type", task_type)
    assert result.returncode == 0, result.stdout + result.stderr
    assert _declared(desk_repo, slug) == []


def test_evidence_can_only_add_to_the_type_floor(desk_repo: Path) -> None:
    result = _cli(
        desk_repo, "add", "task", "--title", "Explicit", "--task-type", "task.code", "--evidence", "commit", "document"
    )
    assert result.returncode == 1
    assert "--evidence removes closeout evidence the task type requires" in result.stdout

    added = _cli(
        desk_repo,
        "add",
        "task",
        "--title",
        "Added",
        "--task-type",
        "task.code",
        "--evidence",
        "tests",
        "commit",
        "atom",
        "materialization",
        "document",
    )
    assert added.returncode == 0, added.stdout + added.stderr
    assert _declared(desk_repo, "task-added") == ["tests", "commit", "atom", "materialization", "document"]


def test_evidence_alone_defaults_to_code_floor(desk_repo: Path) -> None:
    result = _cli(desk_repo, "add", "task", "--title", "Only evidence", "--evidence", "external")
    assert result.returncode == 1
    assert "--evidence removes closeout evidence the task type requires" in result.stdout


# ---------------------------------------------------------------- verify --run-dir
RUN_DIR_REL = "runs/subagents/20260101-000000-task-x"
RUN_EVIDENCE = ["board.txt", "task.txt", "git-status.txt", "result-summary.md"]


def _run_dir(root: Path, *names: str) -> Path:
    run_dir = root / RUN_DIR_REL
    run_dir.mkdir(parents=True, exist_ok=True)
    for name in names:
        _write(run_dir / name, f"{name}\n")
    return run_dir


def test_verify_with_an_incomplete_run_dir_names_the_missing_file_like_commit(repo: Path) -> None:
    root = repo
    _write_declared_task(root, task_type="task.external", references=[URL], files=[])
    run_dir = _run_dir(root, *(name for name in RUN_EVIDENCE if name != "task.txt"))

    result = _cli(root, "closeout", "verify", "--task", TASK_ID, "--run-dir", RUN_DIR_REL)
    assert result.stdout.strip(), result.stderr
    report = json.loads(result.stdout)
    assert result.returncode == 1
    assert report["ok"] is False
    expected = f"Missing required evidence in {run_dir.resolve()}: task.txt"
    assert {"code": "missing_run_evidence", "message": expected} in report["findings"]
    # The declared evidence itself was found; only the run dir is short.
    assert report["found"] == ["external"]

    before = _git(root, "rev-parse", "HEAD")
    closed = _cli(root, "closeout", "commit", "--task", TASK_ID, "--run-dir", RUN_DIR_REL, "--paths", TASK_REL)
    assert closed.returncode != 0
    assert expected in closed.stdout + closed.stderr
    assert _git(root, "rev-parse", "HEAD") == before


def test_verify_with_a_complete_run_dir_is_ok(repo: Path) -> None:
    root = repo
    _write_declared_task(root, task_type="task.external", references=[URL], files=[])
    _run_dir(root, *RUN_EVIDENCE)

    result = _cli(root, "closeout", "verify", "--task", TASK_ID, "--run-dir", RUN_DIR_REL)
    assert result.stdout.strip(), result.stderr
    report = json.loads(result.stdout)
    assert result.returncode == 0, result.stdout + result.stderr
    assert report["ok"] is True
    assert report["findings"] == []


def test_verify_without_run_dir_ignores_run_evidence(repo: Path) -> None:
    root = repo
    _write_declared_task(root, task_type="task.external", references=[URL], files=[])
    _run_dir(root)  # an empty run dir exists, but verify was not pointed at it

    report, result = _verify(root)
    assert result.returncode == 0
    assert report["ok"] is True
    assert all(finding.get("code") != "missing_run_evidence" for finding in report["findings"])


def test_commit_and_verify_share_the_run_evidence_helper(tmp_path: Path) -> None:
    from deskops.core.closure import ClosureService

    (tmp_path / "board.txt").write_text("b\n", encoding="utf-8")
    assert ClosureService.missing_run_evidence(tmp_path) == ["task.txt", "git-status.txt", "result-summary.md"]
    source = (Path(__file__).resolve().parents[2] / "deskops" / "core" / "closure.py").read_text(encoding="utf-8")
    assert source.count("self.missing_run_evidence(resolved_run_dir)") == 2


# ---------------------------------------------------------------- receipts follow the verdict
def _evidence_receipts(root: Path, fact: str) -> list[dict]:
    directory = root / "desk" / "reviews" / TASK_ID
    receipts = []
    for path in sorted(directory.glob(f"evidence-{fact}-*.md")):
        receipts.append(yaml.safe_load(path.read_text(encoding="utf-8").split("---", 2)[1]))
    return receipts


def _code_task_with_its_evidence(root: Path) -> None:
    (root / "tests").mkdir(exist_ok=True)
    shutil.copyfile(__file__, root / "tests" / Path(__file__).name)
    _write(root / "feature.py", "x = 1\n")
    _git(root, "add", "tests", "feature.py")
    _git(root, "commit", "-q", "-m", "feature")
    refs = [f"tests/{Path(__file__).name}", _git(root, "rev-parse", "HEAD")]
    _write_declared_task(root, task_type="task.code", references=refs, files=["feature.py"])


def test_a_changed_verdict_on_the_same_input_writes_a_new_receipt_and_unblocks_closeout(repo: Path) -> None:
    from deskops.operations import DeskopsOperations

    root = repo
    _code_task_with_its_evidence(root)
    closure = DeskopsOperations(root).closure
    green = closure.verify_task_closeout(TASK_ID)["gates"]
    red = json.loads(json.dumps(green))
    red["tests"].update(ok=False, findings=[{"code": "tests_failed", "message": "the suite is red"}])
    # The gate in red: same tests items, verdict rejected.
    written = closure._write_evidence_receipts(root / TASK_REL, TASK_ID, ["tests"], red)
    assert written == [f"review-{TASK_ID}-evidence-tests-1"]
    assert [r["verdict"] for r in _evidence_receipts(root, "tests")] == ["rejected"]

    # Fixed without changing the fact's input: verify writes the accepted receipt.
    report, _ = _verify(root)
    assert report["ok"], report
    receipts = _evidence_receipts(root, "tests")
    assert [r["verdict"] for r in receipts] == ["rejected", "accepted"]
    assert receipts[0]["input_sha256"] == receipts[1]["input_sha256"]

    closed = _commit_no_run(root, TASK_REL)
    assert closed.returncode == 0, closed.stdout + closed.stderr
    assert "[rules/rule-closeout-task-code]" not in closed.stdout

    # Symmetric: back to rejected on the same input writes yet another receipt.
    assert closure._write_evidence_receipts(root / TASK_REL, TASK_ID, ["tests"], red) == [
        f"review-{TASK_ID}-evidence-tests-3"
    ]


def test_two_green_verifies_do_not_duplicate_receipts(repo: Path) -> None:
    root = repo
    _code_task_with_its_evidence(root)
    first, _ = _verify(root)
    assert first["ok"], first
    directory = root / "desk" / "reviews" / TASK_ID
    before = sorted(path.name for path in directory.glob("evidence-*.md"))
    assert before
    second, _ = _verify(root)
    assert second["ok"], second
    assert sorted(path.name for path in directory.glob("evidence-*.md")) == before


# ---------------------------------------------------------------- generated artifacts
def _generated_artifact_findings(root: Path, files: list[str]) -> list[str]:
    for name in files:
        suffix = Path(name).suffix
        _write(root / name, '{"value": 1}\n' if suffix == ".json" else "value: 1\n")
    _git(root, "add", *files)
    _git(root, "commit", "-q", "-m", "artifacts")
    _write_declared_task(root, task_type="task.code", references=[_git(root, "rev-parse", "HEAD")], files=files)
    report, _ = _verify(root)
    return [
        item["path"] for item in report["findings"] if item["code"] == "generated_artifact_missing_declared_sources"
    ]


def test_golden_json_with_a_yaml_sibling_under_tests_fixtures_is_not_a_generated_artifact(repo: Path) -> None:
    files = ["tests/fixtures/golden/output/message_ack.json", "tests/fixtures/golden/output/message_ack.yaml"]
    assert _generated_artifact_findings(repo, files) == []


def test_markdown_with_a_yaml_sibling_outside_tests_fixtures_is_still_a_generated_artifact(repo: Path) -> None:
    files = ["docs/diagrams/flow.md", "docs/diagrams/flow.yaml"]
    assert _generated_artifact_findings(repo, files) == ["docs/diagrams/flow.md"]
