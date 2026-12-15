"""El filtro de tareas por tags generaliza el de host: AND, ``ns:none`` y alias ``host=``.

Cubre el núcleo en proceso contra la fixture ``desk``: ``list_tasks(tags=...)`` y
``next_action_report(tags=...)`` exigen cada ``namespace:valor`` en los tags efectivos
(heredados incluidos), ``owner`` es la persona responsable (``owner:<nombre>``) y
``host=`` queda como alias de ``tags=["host:<v>"]``.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from deskops.core.task_view import Task, host_of, owner_of
from deskops.operations import DeskopsOperations


def _make_task(root: Path, title: str, tags: list[str], inherits_from: list[str] | None = None) -> str:
    bundle = DeskopsOperations(root).create_task_bundle(
        {
            "title": title,
            "goal": "goal de ejemplo",
            "scope": "alcance de ejemplo",
            "implementation_path": "sin implementación",
            "validation": ["pytest"],
            "done_when": "hecho",
            "task_type": "task.code",
            "tags": tags,
            **({"inherits_from": inherits_from} if inherits_from else {}),
        }
    )
    return bundle.task_id


def _ids(tasks) -> set[str]:
    return {task.id for task in tasks}


def test_tag_filter_without_namespace_is_an_error(desk) -> None:
    with pytest.raises(ValueError, match="namespace:value"):
        DeskopsOperations(desk.root).list_tasks(tags=["ownerjp"])


def test_task_owner_and_host_from_effective_tags() -> None:
    task = Task(
        id="task-x",
        title="X",
        status="draft",
        summary="",
        tags=[],
        current_node="ritual-execution",
        history=[],
        goal="",
        scope="",
        references=[],
        depends_on=[],
        pills=[],
        files=[],
        implementation_path="",
        validation=[],
        done_when="",
        effective_tags=["host:robocop2", "owner:jp"],
    )
    assert task.host == "robocop2"
    assert task.owner == "jp"
    assert host_of(task.effective_tags) == "robocop2"
    assert owner_of(task.effective_tags) == "jp"
    assert owner_of([]) is None


def test_list_tasks_filters_by_tags_and(desk) -> None:
    root = desk.root
    robo = _make_task(root, "Robo task", ["host:robocop2", "owner:jp", "layer:cli"])
    local = _make_task(root, "Local task", ["host:local", "owner:ana"])
    plain = _make_task(root, "Plain task", [])

    operations = DeskopsOperations(root)
    assert robo in _ids(operations.list_tasks(tags=["owner:jp"]))
    assert local not in _ids(operations.list_tasks(tags=["owner:jp"]))
    assert _ids(operations.list_tasks(tags=["host:robocop2", "layer:cli"])) == {robo}
    assert _ids(operations.list_tasks(tags=["host:robocop2", "owner:ana"])) == set()
    assert plain in _ids(operations.list_tasks(tags=["owner:none"]))
    assert robo not in _ids(operations.list_tasks(tags=["owner:none"]))
    # `host=` sigue como alias de `tags=["host:<v>"]`.
    assert _ids(operations.list_tasks(host="robocop2")) == {robo}
    assert _ids(operations.list_tasks(host="robocop2", tags=["owner:jp"])) == {robo}
    assert _ids(operations.list_tasks(host="robocop2", tags=["owner:ana"])) == set()
    assert plain in _ids(operations.list_tasks(host="none"))


def test_list_tasks_tags_include_inherited(desk) -> None:
    root = desk.root
    parent = _make_task(root, "Parent task", ["owner:jp", "host:robocop2"])
    child = _make_task(root, "Child task", [], inherits_from=[parent])

    operations = DeskopsOperations(root)
    listed = {task.id: task for task in operations.list_tasks(tags=["owner:jp"])}
    assert child in listed
    assert listed[child].owner == "jp"
    assert listed[child].host == "robocop2"


def test_next_action_report_filters_by_tags(desk) -> None:
    root = desk.root
    _make_task(root, "Robo task", ["host:robocop2", "owner:jp", "layer:cli"])
    _make_task(root, "Local task", ["host:local", "owner:ana"])

    operations = DeskopsOperations(root)
    report = operations.next_action_report(tags=["owner:jp", "layer:cli"])
    assert report["task"]["title"] == "Robo task"
    assert report["task"]["owner"] == "jp"
    assert report["task"]["host"] == "robocop2"

    report = operations.next_action_report(host="local")
    assert report["task"]["title"] == "Local task"
    assert report["task"]["owner"] == "ana"


def test_an_existing_store_gets_the_owner_namespace_on_sync(tmp_path) -> None:
    """A store that already declares its namespaces still gets ``owner`` (a flat namespace)."""
    from sldb.api import TagNamespace

    from deskops.core.atom_tags import FLAT_NAMESPACES, wanted_tag_declaration

    current = [TagNamespace(name="host", hierarchical=False), TagNamespace(name="layer", hierarchical=True)]
    namespaces, _ = wanted_tag_declaration(tmp_path, current)
    owner = next(item for item in namespaces if item.name == "owner")
    assert "owner" in FLAT_NAMESPACES
    assert owner.hierarchical is False
    assert owner.definition
