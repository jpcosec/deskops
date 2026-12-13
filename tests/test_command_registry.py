"""The declared command registry must match the frozen CLI surface.

The help goldens were captured from the hand-built parser by
task-rw-f1-output-golden-files, so comparing registry paths against that
directory catches both dropped commands and accidental new ones.
"""

from __future__ import annotations

from pathlib import Path

from deskops.surfaces.cli import model_introspection, registry
from deskops.surfaces.cli.registry import command_for_path, command_registry

HELP_GOLDENS = Path(__file__).resolve().parent / "fixtures" / "golden" / "help"


def _golden_command_paths() -> set[tuple[str, ...]]:
    paths: set[tuple[str, ...]] = set()
    for path in HELP_GOLDENS.glob("deskops_*.txt"):
        if path.name == "deskops.txt":
            continue
        paths.add(tuple(path.stem.split("_")[1:]))
    return paths


def test_registry_paths_match_help_goldens() -> None:
    declared = {command.path for command in command_registry()}

    assert declared == _golden_command_paths()


def test_registry_paths_are_unique_and_have_parents() -> None:
    commands = command_registry()
    paths = [command.path for command in commands]

    assert len(paths) == len(set(paths))
    declared = set(paths)
    for path in paths:
        assert path
        if len(path) > 1:
            assert path[:-1] in declared


MUTATING_COMMANDS: set[tuple[str, ...]] = {
    ("config",),
    ("config", "set"),
    ("doctor",),
    ("bootstrap",),
    ("init",),
    ("message",),
    ("message", "send"),
    ("message", "ack"),
    ("queue",),
    ("queue", "add"),
    ("queue", "run"),
    ("queue", "job"),
    ("queue", "job", "set"),
    ("dispatch",),
    ("dispatch", "start"),
    ("dispatch", "reap"),
    ("runs",),
    ("runs", "register"),
    ("test",),
    ("test", "targeted"),
    ("integrate",),
    ("review",),
    ("review", "node"),
    ("review", "preflight"),
    ("review", "bundle"),
    ("review", "dispose"),
    ("review", "record"),
    ("promote",),
    ("promote", "inbox-to-drawer-task"),
    ("drawer",),
    ("drawer", "remove"),
    ("issue",),
    ("issue", "close"),
    ("add",),
    ("add", "task"),
    ("add", "pill"),
    ("add", "ritual"),
    ("add", "board"),
    ("add", "atom"),
    ("add", "materialization"),
    ("add", "repository"),
    ("add", "inbox-note"),
    ("add", "faq-doc"),
    ("add", "step"),
    ("add", "role"),
    ("add", "runtime-profile"),
    ("edit",),
    ("edit", "task"),
    ("edit", "pill"),
    ("edit", "ritual"),
    ("edit", "board"),
    ("edit", "atom"),
    ("edit", "materialization"),
    ("edit", "repository"),
    ("edit", "review"),
    ("edit", "inbox-note"),
    ("edit", "faq-doc"),
    ("edit", "step"),
    ("edit", "role"),
    ("edit", "runtime-profile"),
    ("bind",),
    ("bind", "pill"),
    ("advance",),
    ("advance", "task"),
    ("repo",),
    ("repo", "register"),
    ("repo", "whoami"),
    ("repo", "remove"),
    ("retire",),
    ("desk",),
    ("desk", "install"),
    ("desk", "migrate"),
    ("desk", "replace"),
    ("desk", "update"),
    ("tags",),
    ("tags", "migrate"),
    ("atoms",),
    ("atoms", "add-namespace"),
    ("atoms", "reorganize"),
    ("atoms", "create"),
    ("atoms", "delete"),
    ("atoms", "merge"),
    ("atoms", "crossroad"),
    ("atoms", "proto"),
    ("atoms", "type"),
    ("atoms", "citations"),
    ("graph",),
    ("graph", "build"),
    ("graph", "reflect"),
    ("materialize",),
    ("closeout",),
    ("closeout", "commit"),
    ("closeout", "supersede"),
    ("closeout", "defer"),
    ("closeout", "retire"),
    ("closeout", "resolved-by"),
    ("closeout", "verify"),
    ("runtime",),
    ("runtime", "init"),
    ("runtime", "stop"),
    ("runtime", "template"),
}


def test_mutating_commands_are_declared_explicitly() -> None:
    """Every command that writes desk files, the store, or git must say so."""
    declared = {command.path for command in command_registry() if command.mutates}

    assert declared == MUTATING_COMMANDS


def test_command_registry_and_command_for_path_are_cached(monkeypatch) -> None:
    import pytest

    assert command_registry() is command_registry()
    monkeypatch.setattr(registry, "_commands", lambda: (_ for _ in ()).throw(AssertionError("rebuilt")))
    cmd = command_for_path(("add", "task"))
    assert cmd.path == ("add", "task")
    with pytest.raises(KeyError):
        command_for_path(("no", "such", "command"))


def test_introspect_model_builds_json_schema_once_per_model(monkeypatch) -> None:
    from enum import Enum
    from typing import Annotated

    from pydantic import BaseModel, Field

    class _Color(str, Enum):  # noqa: UP042  enum str clasico a proposito para introspeccion
        RED = "red"
        BLUE = "blue"

    class _SampleModel(BaseModel):
        color: _Color = _Color.RED
        tag: Annotated[str, Field(pattern=r"^[a-z]+$")] = "ok"

    calls = 0
    real_adapter = model_introspection.TypeAdapter

    class _CountingAdapter:
        def __init__(self, model: type[BaseModel]) -> None:
            self._inner = real_adapter(model)

        def json_schema(self) -> dict:
            nonlocal calls
            calls += 1
            return self._inner.json_schema()

    monkeypatch.setattr(model_introspection, "TypeAdapter", _CountingAdapter)
    model_introspection._model_json_schema.cache_clear()
    model_introspection._introspect_model_cached.cache_clear()
    try:
        first = model_introspection.introspect_model(_SampleModel)
        second = model_introspection.introspect_model(_SampleModel)
        assert calls == 1
        assert [f.choices for f in first] == [("red", "blue"), None]
        assert [f.pattern for f in first] == [None, r"^[a-z]+$"]
        assert first == second
        assert first is not second
    finally:
        model_introspection._model_json_schema.cache_clear()
        model_introspection._introspect_model_cached.cache_clear()
