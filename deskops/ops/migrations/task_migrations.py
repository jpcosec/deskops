"""Migrations of old task documents: local task-type models, legacy states and frontmatter keys.
Kept until the migrations are retired (their own task)."""

from __future__ import annotations

import importlib
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from deskops.core.util import _yaml_scalar, frontmatter, frontmatter_mapping

_FRONTMATTER_RE = re.compile(r"\A---\n(.*?)\n---\n", re.S)


def _task_frontmatter(path: Path) -> tuple[dict, str] | None:
    text = path.read_text(encoding="utf-8")
    if frontmatter_mapping(text) is None:
        if _FRONTMATTER_RE.match(text):
            # A frontmatter block is there but does not parse: report it instead of
            # silently skipping the task (`frontmatter_mapping` returns None for both
            # "no block" and "unreadable block"; the callers already catch YAMLError).
            raise yaml.YAMLError(f"unreadable frontmatter in {path.name}")
        return None
    return frontmatter(text), text


def discover_local_task_type_models(desk_dir: Path) -> list[tuple[str, str]]:
    """``(model_ref, class_name)`` for every ``TaskDoc`` subclass defined in ``desk/models/*.py``."""
    from deskops.core.models import TaskDoc

    models_dir = desk_dir / "models"
    if not models_dir.is_dir():
        return []
    desk_root = str(desk_dir.resolve())
    added = desk_root not in sys.path
    if added:
        sys.path.insert(0, desk_root)
    found: list[tuple[str, str]] = []
    try:
        for path in sorted(models_dir.glob("*.py")):
            if path.name.startswith("_"):
                continue
            module_name = f"models.{path.stem}"
            try:
                module = importlib.import_module(module_name)
            except Exception:
                continue
            for name in dir(module):
                obj = getattr(module, name, None)
                if (
                    isinstance(obj, type)
                    and issubclass(obj, TaskDoc)
                    and obj is not TaskDoc
                    and getattr(obj, "__module__", "") == module.__name__
                ):
                    found.append((f"{module_name}:{name}", name))
    finally:
        if added:
            sys.path.remove(desk_root)
    return found


def pending_local_task_type_models(root: Path) -> list[str]:
    """Desk-local task type models that are not registered yet, as readable labels."""
    store_dir = root / ".sldb"
    if not store_dir.exists():
        return []
    try:
        from deskops.ops.bootstrap import SLDBBootstrap

        registered = {name for name in SLDBBootstrap()._registered_model_entries(store_dir)}
    except Exception:
        registered = set()
    return [
        f"{module_ref} ({class_name})"
        for module_ref, class_name in discover_local_task_type_models(root / "desk")
        if class_name not in registered
    ]


def register_local_task_type_models(root: Path) -> list[str]:
    """Register unregistered desk-local task types; one change line per registration."""
    from sldb.api import add_model

    from deskops.ops.bootstrap import SLDBBootstrap

    store_dir = root / ".sldb"
    if not store_dir.exists():
        return []
    registered = {name for name in SLDBBootstrap()._registered_model_entries(store_dir)}
    pythonpath = str((root / "desk").resolve())
    changes: list[str] = []
    for module_ref, class_name in discover_local_task_type_models(root / "desk"):
        if class_name in registered:
            continue
        try:
            add_model(store_dir, module_ref, pythonpath=pythonpath)
        except Exception as exc:
            raise RuntimeError(f"could not register desk-local task type {class_name}: {exc}") from exc
        changes.append(f"registered {class_name} from {module_ref}")
    return changes


# ---------------------------------------------------------------------------
# Tasks with a legacy lifecycle state (desks migrated before CC31): a terminal or drawer status
# with an empty history at a node, or a non-terminal one (active, ready_for_closeout) with an
# empty history. TaskDoc's validator (CC37) rejects them on every model read,
# so they are listed from the frontmatter, one finding per document, and the migration table of
# ``deskops.core.models.task_lifecycle.legacy_state_migration`` writes the frontmatter directly.


@dataclass(frozen=True)
class LegacyTaskState:
    """One task under ``desk/tasks`` or ``desk/drawer/tasks`` whose lifecycle TaskDoc's validator rejects."""

    path: Path
    rel: str
    task_id: str
    errors: list[str]
    #: ``{field: (before, after)}`` the table writes; empty when the table does not decide it.
    changes: dict[str, tuple[Any, Any]] = field(default_factory=dict)
    #: The task's summary before the migration (the migration to draft prepends its note to it).
    summary: str = ""

    def written_fields(self, today: Any = None) -> dict[str, Any]:
        """The frontmatter fields the migration writes: the table's, plus the summary with the
        migration note when the status moves to draft (n2). The note is not a report line."""
        from deskops.core.models.task_lifecycle import MIGRATED_STATUS, summary_with_migration_note

        written = {name: after for name, (_before, after) in self.changes.items()}
        if self.changes.get("status", (None, None))[1] == MIGRATED_STATUS:
            written["summary"] = summary_with_migration_note(self.summary, str(self.changes["status"][0]), today)
        return written

    def migration_lines(self) -> list[str]:
        """``<file>: <field> <before> -> <after>``, one per changed field (b4)."""
        return [f"{self.rel}: {name} {_state_value(a)} -> {_state_value(b)}" for name, (a, b) in self.changes.items()]

    def finding(self) -> str:
        from deskops.core.models.task_lifecycle import UNMIGRATABLE_SUGGESTION

        return f"{self.rel}: {'; '.join(self.errors)}. To fix it, {UNMIGRATABLE_SUGGESTION}."


def _state_value(value: Any) -> str:
    if isinstance(value, list):
        return "[" + ", ".join(str(item) for item in value) + "]"
    return str(value) if value not in ("", None) else "''"


def _task_files(root: Path) -> list[Path]:
    """Every task file, active or deferred: ``desk/tasks`` and ``desk/drawer/tasks``."""
    files: list[Path] = []
    for tasks_dir in (root / "desk" / "tasks", root / "desk" / "drawer" / "tasks"):
        if tasks_dir.is_dir():
            files.extend(p for p in tasks_dir.glob("*.md") if p.name != "Board.md" and not p.name.startswith("board-"))
    return sorted(files)


def _model_errors(text: str) -> list[str]:
    """Why ``TaskDoc`` rejects the document; ``[]`` when it reads it."""
    from pydantic import ValidationError
    from sldb.api import extract_payload

    from deskops.core.models import TaskDoc
    from deskops.core.models.validation import validation_messages

    try:
        extract_payload(TaskDoc, text)
    except ValidationError as exc:
        return validation_messages(exc)
    except Exception as exc:  # noqa: BLE001 - any reason the model cannot read it is the finding
        return [str(exc)]
    return []


def legacy_task_states(root: Path) -> tuple[list[LegacyTaskState], list[LegacyTaskState]]:
    """``(migratable, unmigratable)``: the tasks the model rejects, read from their frontmatter.

    Each task is validated on its own, so one invalid document does not stop the walk (b8). A
    task whose lifecycle the table decides is migratable; any other rejected task is a finding
    with the validator's text and the fixed suggestion (b1).
    """
    from deskops.core.models.task_lifecycle import legacy_state_migration, lifecycle_errors

    migratable: list[LegacyTaskState] = []
    unmigratable: list[LegacyTaskState] = []
    for path in _task_files(root):
        rel = path.relative_to(root).as_posix()
        try:
            parsed = _task_frontmatter(path)
        except (yaml.YAMLError, UnicodeDecodeError) as exc:
            unmigratable.append(LegacyTaskState(path, rel, path.stem, [f"unreadable frontmatter: {exc}"]))
            continue
        if parsed is None:
            continue
        data, text = parsed
        raw_history = data.get("history") or []
        history = [str(h) for h in raw_history] if isinstance(raw_history, list) else [str(raw_history)]
        status, node = str(data.get("status") or ""), str(data.get("current_node") or "")
        task_id = str(data.get("id") or path.stem)
        errors = lifecycle_errors(status, node, history)
        if not errors:
            errors = _model_errors(text)
            if errors:
                unmigratable.append(LegacyTaskState(path, rel, task_id, errors))
            continue
        changes = legacy_state_migration(status, node, history)
        target = migratable if changes else unmigratable
        summary = data.get("summary")
        target.append(
            LegacyTaskState(path, rel, task_id, errors, changes or {}, "" if summary is None else str(summary))
        )
    return migratable, unmigratable


def _migrated_frontmatter(frontmatter: str, changes: dict[str, Any]) -> str:
    """The frontmatter with only the named top-level fields rewritten, so nothing else moves.

    A field is its ``name:`` line plus the block-list items under it (``- x`` or indented);
    a scalar is written plain (``''`` when empty, single-quoted when YAML would not read it back
    as the same string), a list as a block list. A missing field is appended.
    """
    lines = frontmatter.split("\n")
    for name, after in changes.items():
        if isinstance(after, list):
            value_lines = [f"{name}:"] + [f"- {item}" for item in after]
        else:
            value_lines = [f"{name}: {_yaml_scalar(after)}" if after else f"{name}: ''"]
        index = next((i for i, line in enumerate(lines) if line.startswith(f"{name}:")), None)
        if index is None:
            lines.extend(value_lines)
            continue
        end = index + 1
        while end < len(lines) and lines[end][:1] in (" ", "-"):
            end += 1
        lines[index:end] = value_lines
    return "\n".join(lines)


def rewrite_task_fields(path: Path, changes: dict[str, Any]) -> list[str]:
    """Write ``changes`` into a task's frontmatter without the model; ``[]`` once ``TaskDoc``
    reads the result, else why not (and the file is restored byte for byte).

    For a task the model rejects, which no model write can load: the migration of legacy
    states and ``closeout supersede`` of an incoherent task.
    """
    original = path.read_bytes()
    text = original.decode("utf-8")
    match = _FRONTMATTER_RE.match(text)
    if match is None:
        return ["no frontmatter"]
    new_text = "---\n" + _migrated_frontmatter(match.group(1), changes) + "\n---\n" + text[match.end() :]
    path.write_text(new_text, encoding="utf-8")
    if errors := _model_errors(new_text):
        path.write_bytes(original)
        return errors
    return []


def migrate_legacy_task_states(root: Path) -> tuple[list[str], list[LegacyTaskState]]:
    """Write the table's fields into each migratable task; ``(lines, not migrated)``.

    The write goes to the file, not through sldb: sldb's untrack and model registration rebuild
    every document of the model and fail on any other invalid task, so the document route cannot
    write one task while another is still invalid. The new text is validated with ``TaskDoc``
    on its own; a task it still rejects is restored byte for byte and reported. The store's
    indexes are refreshed afterwards with the rest of ``desk update --apply``. Idempotent: a
    migrated task is coherent, so a second run finds nothing.
    """
    migratable, _ = legacy_task_states(root)
    lines: list[str] = []
    failed: list[LegacyTaskState] = []
    for state in migratable:
        if errors := rewrite_task_fields(state.path, state.written_fields()):
            failed.append(
                LegacyTaskState(
                    state.path,
                    state.rel,
                    state.task_id,
                    [f"not migrated, the result is still invalid: {'; '.join(errors)}"],
                )
            )
            continue
        lines.extend(state.migration_lines())
    return lines, failed


# Frontmatter keys of tasks written before the TaskDoc migration that TaskDoc does not declare:
# the model ignores them on read, but every model write (``write_doc``) refuses to erase them.
# The list is closed; any other undeclared key keeps that refusal.
LEGACY_FRONTMATTER_KEYS = ("checklists", "routine")


@dataclass(frozen=True)
class LegacyFrontmatterKey:
    """One legacy key in the frontmatter of a task under ``desk/tasks`` or ``desk/drawer/tasks``."""

    path: Path
    rel: str
    key: str
    value: Any

    def pending_line(self) -> str:
        return f"{self.rel}: legacy frontmatter key {self.key}"

    def removed_line(self) -> str:
        previous = json.dumps(self.value, ensure_ascii=False, default=str, separators=(",", ":"))
        return f"{self.rel}: removed {self.key} = {previous}"


def legacy_frontmatter_keys(root: Path) -> list[LegacyFrontmatterKey]:
    """The legacy keys of each task's frontmatter, in path order and, within a file, in the
    order of ``LEGACY_FRONTMATTER_KEYS``. A task whose frontmatter cannot be read is skipped:
    ``legacy_task_states`` already reports it as an invalid task."""
    found: list[LegacyFrontmatterKey] = []
    for path in _task_files(root):
        try:
            parsed = _task_frontmatter(path)
        except (yaml.YAMLError, UnicodeDecodeError):
            continue
        if parsed is None:
            continue
        data = parsed[0]
        rel = path.relative_to(root).as_posix()
        found.extend(LegacyFrontmatterKey(path, rel, key, data[key]) for key in LEGACY_FRONTMATTER_KEYS if key in data)
    return found


def _without_top_level_keys(frontmatter: str, keys: set[str]) -> str:
    """The frontmatter text without the blocks of ``keys``: each one's ``key:`` line plus the
    lines under it (indented, ``- `` items, and blank lines inside an indented block). Every
    other line keeps its text and order."""
    lines = frontmatter.split("\n")
    kept: list[str] = []
    index = 0
    while index < len(lines):
        line = lines[index]
        if not any(line.startswith(f"{key}:") for key in keys):
            kept.append(line)
            index += 1
            continue
        index += 1
        while index < len(lines):
            current = lines[index]
            if current[:1] in (" ", "-"):
                index += 1
                continue
            if current == "":
                following = next((rest for rest in lines[index:] if rest != ""), "")
                if following[:1] in (" ", "-"):
                    index += 1
                    continue
            break
    return "\n".join(kept)


def migrate_legacy_frontmatter_keys(root: Path) -> tuple[list[str], list[LegacyTaskState]]:
    """Remove the legacy keys from each task's frontmatter; ``(lines, not migrated)``.

    The edit is textual: only the keys' blocks go, the rest of the file is kept byte for byte.
    A file is written only when its frontmatter, read back, is the previous one without exactly
    those keys; otherwise it is left as it was and reported. Idempotent.
    """
    lines: list[str] = []
    failed: list[LegacyTaskState] = []
    for path, items in _legacy_items_by_path(root).items():
        rel = items[0].rel
        text = path.read_text(encoding="utf-8")
        match = _FRONTMATTER_RE.match(text)
        keys = {item.key for item in items}
        # Legítimo: migración de frontmatter viejo que el modelo ya no lee; se verifica la edición textual.
        before = (yaml.safe_load(match.group(1)) or {}) if match else None
        new_frontmatter = _without_top_level_keys(match.group(1), keys) if match else ""
        try:
            after = yaml.safe_load(new_frontmatter) or {}
        except yaml.YAMLError:
            after = None
        expected = _expected_without_keys(before, keys)
        if expected is None or after != expected:
            failed.append(
                LegacyTaskState(
                    path,
                    rel,
                    _legacy_task_id(before, path),
                    [
                        f"legacy frontmatter keys not removed ({', '.join(sorted(keys))}): the textual edit would "
                        f"change other fields"
                    ],
                )
            )
            continue
        path.write_text("---\n" + new_frontmatter + "\n---\n" + text[match.end() :], encoding="utf-8")
        lines.extend(item.removed_line() for item in items)
    return lines, failed


def _legacy_items_by_path(root: Path) -> dict[Path, list[LegacyFrontmatterKey]]:
    by_path: dict[Path, list[LegacyFrontmatterKey]] = {}
    for item in legacy_frontmatter_keys(root):
        by_path.setdefault(item.path, []).append(item)
    return by_path


def _expected_without_keys(before: Any, keys: set[str]) -> dict[str, Any] | None:
    return {k: v for k, v in before.items() if k not in keys} if isinstance(before, dict) else None


def _legacy_task_id(before: Any, path: Path) -> str:
    return str(before.get("id") or path.stem) if isinstance(before, dict) else path.stem
