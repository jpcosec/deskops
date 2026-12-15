"""Run only the tests that cover what changed, and leave a receipt.

Before CI runs the whole suite, a task (or a phase, or a local pre-commit
hook) wants to know whether the files it touched break their own tests.
``changed_files`` reads what mutated — ``git diff --name-only <base>`` plus
``git status`` (untracked included, so a brand-new module counts) — and
``select_tests`` maps each changed path to the tests that cover it:

- a changed test file covers itself;
- a changed module covers the tests that import it (the code->test edges come
  from ``sldb.api.code.code_facts`` over the tests and the changed modules —
  ``attrs.imports``/``attrs.nested_imports`` of each module fact, relative
  imports resolved against the importing module — so deskops parses no Python
  itself and no stored graph has to be built first), the test file named after
  it (``pkg/mod.py`` -> ``tests/test_mod.py``) and any test that mentions its
  path as text;
- a task named with ``--task`` adds the tests its declared ``files`` and
  ``validation`` already name;
- a changed ``conftest.py`` or pytest configuration is shared by the whole
  suite, so it selects everything rather than guessing.

A changed code file with no covering test is reported as unmapped (exit 3)
instead of passing silently: the receipt says what was not covered, and CI
still runs the full suite.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sldb.api import code_facts

from deskops.core.errors import UsageError
from deskops.core.util import frontmatter
from deskops.runtime.git import _git

RECEIPT_DIR = Path("runs") / "targeted-tests"
RECEIPT_NAME = "receipt.json"
LOG_NAME = "validation.log"
FULL_SELECTION_FILES = {"pyproject.toml", "pytest.ini", "setup.cfg", "tox.ini", ".coveragerc"}
PY_TOKEN_RE = re.compile(r"[\w./-]+\.py")


@dataclass
class Selection:
    """The tests chosen for a set of changed files, and why each was chosen."""

    selected: list[str] = field(default_factory=list)
    mapping: dict[str, list[str]] = field(default_factory=dict)
    reasons: dict[str, list[str]] = field(default_factory=dict)
    unmapped_code: list[str] = field(default_factory=list)
    unmapped: list[str] = field(default_factory=list)
    full_selection: bool = False
    task_id: str | None = None


def _git_text(root: Path, *argv: str) -> str:
    result = _git(root, *argv)
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip()
        raise UsageError(f"git {' '.join(argv[:2])} failed in {root}: {detail}")
    return result.stdout


def changed_files(root: Path, *, base: str = "HEAD") -> list[str]:
    """Paths changed against ``base`` (committed and uncommitted) plus untracked ones.

    ``git diff --name-only <base>`` compares the working tree with the base, so
    it covers committed work on the branch and uncommitted edits alike;
    ``git status`` adds the untracked files the diff cannot see. Receipts this
    operation wrote on a previous run are excluded so they never map anywhere.
    """
    root = Path(root).resolve()
    changed: set[str] = set()

    diff = _git_text(root, "diff", "--name-only", "-z", base, "--")
    changed.update(name for name in diff.split("\0") if name)

    status = _git_text(root, "status", "--porcelain=v1", "-z", "--untracked-files=all")
    tokens = [token for token in status.split("\0")]
    index = 0
    while index < len(tokens):
        entry = tokens[index]
        index += 1
        if len(entry) < 4:
            continue
        path = entry[3:]
        changed.add(path)
        if entry[0] in "RC" or entry[1] in "RC":
            # A rename/copy entry in -z format carries the origin as the next token.
            if index < len(tokens) and tokens[index]:
                changed.add(tokens[index])
            index += 1

    prefix = RECEIPT_DIR.as_posix() + "/"
    return sorted(name for name in changed if not name.startswith(prefix))


def discover_tests(root: Path) -> list[str]:
    """Test files of the repo (``tests/**/test_*.py`` and ``*_test.py``), relative and sorted."""
    tests_dir = Path(root) / "tests"
    if not tests_dir.is_dir():
        return []
    found = [
        path.relative_to(root).as_posix()
        for path in tests_dir.rglob("*.py")
        if path.name.startswith("test_") or path.name.endswith("_test.py")
    ]
    return sorted(found)


def _resolve_import(module: str, entry: str) -> str | None:
    """One import entry as a dotted module: a relative one resolved against the importing module.

    The resolution sldb's own Python component spec applies to the same facts:
    each leading dot climbs one package level of the importing module.
    """
    entry = entry.strip()
    if not entry:
        return None
    if not entry.startswith("."):
        return entry
    level = len(entry) - len(entry.lstrip("."))
    rest = entry[level:]
    return ".".join(module.split(".")[:-level] + ([rest] if rest else [])) or None


def _fact_imports(root: Path, tests: list[str], changed: list[str]) -> tuple[dict[str, set[str]], dict[str, str]]:
    """(imports per test, dotted module per ``.py`` path) from sldb's ``code_facts``.

    One ``code_facts`` call over the test files and the changed ``.py`` modules
    that exist (it refuses missing paths, so a deleted file is left out). Each
    module fact carries ``attrs.module`` and its imports in ``attrs.imports``
    and ``attrs.nested_imports`` — comma-joined per statement, relative ones
    verbatim — so entries are split and resolved with ``_resolve_import``.
    A file without an installed grammar comes back in ``skipped`` and simply
    contributes no imports.
    """
    paths = _existing_fact_paths(root, tests, changed)
    if not paths:
        return {}, {}
    return _imports_from_facts(root, paths, set(tests))


def _existing_fact_paths(root: Path, tests: list[str], changed: list[str]) -> list[str]:
    candidates = [*tests, *(rel for rel in changed if rel.endswith(".py"))]
    return sorted(
        {
            rel
            for rel in candidates
            if not Path(rel).is_absolute() and ".." not in Path(rel).parts and (root / rel).is_file()
        }
    )


def _imports_from_facts(root: Path, paths: list[str], test_set: set[str]) -> tuple[dict[str, set[str]], dict[str, str]]:
    imports: dict[str, set[str]] = {}
    module_of: dict[str, str] = {}
    for fact in code_facts(root, paths)["facts"]:
        if fact.get("kind") != "module" or not fact.get("path"):
            continue
        attrs = fact.get("attrs") or {}
        module = str(attrs.get("module") or "")
        module_of[fact["path"]] = module or _module_of(fact["path"])
        if fact["path"] in test_set:
            imports[fact["path"]] = _fact_test_imports(module, attrs)
    return imports, module_of


def _fact_test_imports(module: str, attrs: dict) -> set[str]:
    found: set[str] = set()
    for entry in [*(attrs.get("imports") or []), *(attrs.get("nested_imports") or [])]:
        for name in str(entry).split(","):
            resolved = _resolve_import(module, name)
            if resolved:
                found.add(resolved)
    return found


def _module_of(rel_path: str) -> str:
    parts = Path(rel_path).with_suffix("").parts
    if parts and parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


def _resolve_task(root: Path, selector: str) -> tuple[str, list[str], list[str]]:
    """(task id, declared files, validation entries) of the task ``selector`` names."""
    from deskops.core import doc_access

    tasks_dir = root / "desk" / "tasks"
    try:
        path = doc_access.resolve_artifact_selector(root, "artifact.task", tasks_dir, selector)
    except (FileNotFoundError, ValueError) as exc:
        raise UsageError(f"task not found: {selector}") from exc
    try:
        from deskops.core.models import TaskDoc

        doc = doc_access.read_doc(path, TaskDoc)
        return (
            str(doc.get("id") or path.stem),
            [str(item) for item in doc.get("files") or []],
            [str(item) for item in doc.get("validation") or []],
        )
    except Exception:  # noqa: BLE001 - a file that does not extract still declares files in its frontmatter
        text = path.read_text(encoding="utf-8", errors="replace")
        declared = frontmatter(text)
        return (
            str(declared.get("id") or path.stem),
            [str(item) for item in declared.get("files") or []],
            [str(item) for item in declared.get("validation") or []],
        )


def _task_declared_tests(root: Path, task_id: str, tests: set[str]) -> tuple[str, dict[str, str]]:
    """Tests a task already declares: its ``files`` that are tests and the ``.py`` paths in its validation."""
    canonical_id, declared_files, validation = _resolve_task(root, task_id)
    declared: dict[str, str] = {}
    for entry in declared_files:
        candidate = entry.strip().strip("\"'")
        if candidate in tests:
            declared[candidate] = f"task:{canonical_id} files"
    for entry in validation:
        for token in PY_TOKEN_RE.findall(entry):
            candidate = token.lstrip("./")
            if candidate in tests:
                declared.setdefault(candidate, f"task:{canonical_id} validation")
    return canonical_id, declared


def select_tests(root: Path, changed: list[str], *, task_id: str | None = None) -> Selection:
    """Map changed paths to the tests that cover them (see the module docstring)."""
    root = Path(root).resolve()
    selection = Selection(task_id=task_id)
    tests = discover_tests(root)
    test_set = set(tests)
    imported_by_test, fact_modules = _fact_imports(root, tests, changed)
    imports = {rel: imported_by_test.get(rel, set()) for rel in tests}
    texts = {rel: (root / rel).read_text(encoding="utf-8", errors="replace") for rel in tests}
    chosen: dict[str, set[str]] = {}

    def add(test: str, reason: str) -> None:
        chosen.setdefault(test, set()).add(reason)

    for rel in changed:
        _select_for_changed(root, rel, selection, tests, test_set, imports, texts, fact_modules, add)

    if task_id:
        canonical_id, declared = _task_declared_tests(root, task_id, test_set)
        selection.task_id = canonical_id
        for test, reason in declared.items():
            add(test, reason)

    selection.selected = sorted(chosen)
    selection.reasons = {test: sorted(chosen[test]) for test in selection.selected}
    return selection


def _receipt_dir(root: Path, receipt_dir: str | Path | None, task_id: str | None) -> Path:
    if receipt_dir is not None:
        resolved = Path(receipt_dir)
        if not resolved.is_absolute():
            resolved = root / resolved
        return resolved.resolve()
    stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
    slug = re.sub(r"[^a-z0-9]+", "-", (task_id or "targeted").lower()).strip("-") or "targeted"
    base_dir = (root / RECEIPT_DIR).resolve()
    candidate = base_dir / f"{stamp}-{slug}"
    counter = 2
    while candidate.exists():
        candidate = base_dir / f"{stamp}-{slug}-{counter}"
        counter += 1
    return candidate


def run_targeted_tests(
    root: Path,
    *,
    base: str = "HEAD",
    task_id: str | None = None,
    receipt_dir: str | Path | None = None,
    dry_run: bool = False,
    runner_python: str | None = None,
) -> dict[str, Any]:
    """Select the tests of what changed against ``base``, run them, and write the receipt.

    Returns the receipt (also written as ``receipt.json`` next to the pytest
    ``validation.log``). Exit semantics are recorded in the receipt:
    ``exit_code`` is pytest's code, 3 when changed code has no covering test,
    and 0 for a passed, dry or no-tests run.
    """
    root = Path(root).resolve()
    started = time.monotonic()
    changed = changed_files(root, base=base)
    selection = select_tests(root, changed, task_id=task_id)

    out_dir = _receipt_dir(root, receipt_dir, selection.task_id or task_id)
    out_dir.mkdir(parents=True, exist_ok=True)

    command: list[str] = []
    output = ""
    exit_code = 0
    if dry_run:
        outcome = "dry_run"
    elif selection.unmapped_code:
        outcome = "unmapped"
        exit_code = 3
    elif not selection.selected:
        outcome = "no_tests"
    else:
        outcome = "passed"

    if not dry_run and selection.selected:
        command = [
            runner_python or sys.executable,
            "-m",
            "pytest",
            "-q",
            "-p",
            "no:cacheprovider",
            *selection.selected,
        ]
        result = subprocess.run(command, cwd=root, capture_output=True, text=True)
        output = result.stdout + result.stderr
        if result.returncode != 0:
            outcome = "failed"
            exit_code = result.returncode or 1
        elif selection.unmapped_code:
            outcome = "unmapped"
            exit_code = 3

    (out_dir / LOG_NAME).write_text(output, encoding="utf-8")
    receipt: dict[str, Any] = {
        "task_id": selection.task_id,
        "base": base,
        "generated_at": datetime.now(UTC).replace(microsecond=0).isoformat(),
        "changed_files": changed,
        "selected_tests": selection.selected,
        "mapping": selection.mapping,
        "reasons": selection.reasons,
        "unmapped_code": selection.unmapped_code,
        "unmapped": selection.unmapped,
        "full_selection": selection.full_selection,
        "command": command,
        "exit_code": exit_code,
        "outcome": outcome,
        "duration_seconds": round(time.monotonic() - started, 3),
        "receipt_path": str((out_dir / RECEIPT_NAME).resolve()),
        "log_path": str((out_dir / LOG_NAME).resolve()),
    }
    (out_dir / RECEIPT_NAME).write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    return receipt


def _full_selection_reason(rel: str) -> str | None:
    path = Path(rel)
    if path.name == "conftest.py" and path.parent.parts[:1] == ("tests",):
        return "full:conftest"
    if rel in FULL_SELECTION_FILES and len(path.parts) == 1:
        return f"full:{rel}"
    return None


def _select_for_changed(root, rel, selection, tests, test_set, imports, texts, fact_modules, add) -> None:
    reason = _full_selection_reason(rel)
    if reason is not None:
        selection.full_selection = True
        selection.mapping[rel] = list(tests)
        for test in tests:
            add(test, reason)
        return
    covered = _covers_changed(root, rel, tests, test_set, imports, texts, fact_modules)
    selection.mapping[rel] = sorted({test for test, _ in covered})
    for test, why in covered:
        add(test, why)
    if not covered:
        selection.unmapped_code.append(rel) if Path(rel).suffix == ".py" else selection.unmapped.append(rel)


def _covers_changed(root, changed_rel, tests, test_set, imports, texts, fact_modules) -> list[tuple[str, str]]:
    """(test, reason) pairs that cover one changed path."""
    found: list[tuple[str, str]] = []
    path = Path(changed_rel)
    if changed_rel in test_set and (root / changed_rel).is_file():
        found.append((changed_rel, f"changed:{changed_rel}"))
    if path.suffix == ".py":
        found.extend(_py_coverages(changed_rel, tests, imports, fact_modules))
    found.extend(_mention_coverages(changed_rel, tests, texts, found))
    return found


def _py_coverages(changed_rel, tests, imports, fact_modules) -> list[tuple[str, str]]:
    path = Path(changed_rel)
    module = fact_modules.get(changed_rel) or _module_of(changed_rel)
    stem = path.stem
    found: list[tuple[str, str]] = []
    for rel in tests:
        if _imports_module(imports[rel], module):
            found.append((rel, f"imports:{module}"))
        elif Path(rel).stem in (f"test_{stem}", f"{stem}_test"):
            found.append((rel, f"name:test_{stem}"))
    return found


def _imports_module(imported: set[str], module: str) -> bool:
    return any(
        name == module or name.startswith(module + ".") or module.startswith(name + ".") for name in imported
    )


def _mention_coverages(changed_rel, tests, texts, found) -> list[tuple[str, str]]:
    found_rels = {rel for rel, _ in found}
    return [
        (rel, f"mentions:{changed_rel}")
        for rel in tests
        if changed_rel in texts[rel] and rel not in found_rels
    ]
