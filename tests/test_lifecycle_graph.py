from __future__ import annotations

from pathlib import Path

import pytest

from deskops.core import doc_access, lifecycle
from deskops.core.models import TaskDoc
from deskops.core.paths import DESK_DATA_PATH, package_pythonpath
from deskops.operations import DeskopsOperations
from deskops.surfaces.cli.main import main
from tests.activation_receipts import accept_receipts

LIFECYCLE_TEMPLATES = Path(__file__).resolve().parents[1] / "deskops" / "data" / "lifecycle"
RULE_TEMPLATES = Path(__file__).resolve().parents[1] / "deskops" / "data" / "rules"
RELATION_DOCS = ("execution-task_hands_to_testing", "testing-task_hands_to_closeout", "closeout-task_completes")


def _run(argv: list[str]) -> tuple[int, str]:
    import contextlib
    import io

    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        code = main(argv)
    return code, buffer.getvalue()


def _lifecycle_tree(root: Path) -> dict[str, bytes]:
    return {path.name: path.read_bytes() for path in sorted((root / "desk" / "lifecycle").glob("*.md"))}


def _managed_templates(linked_rules: set[str] = frozenset()) -> dict[str, bytes]:
    """What `desk/lifecycle/` holds: the graph's documents and the rules (CC32), minus the
    activation/closeout rules a linked package store applies (no local copies then)."""
    return {
        p.name: p.read_bytes()
        for folder in (LIFECYCLE_TEMPLATES, RULE_TEMPLATES)
        for p in folder.glob("*.md")
        if p.stem not in linked_rules
    }


def _task(operations: DeskopsOperations, title: str, **extra: object) -> str:
    payload = {
        "title": title,
        "goal": "g",
        "scope": "s",
        "implementation_path": "i",
        "done_when": "d",
        "validation": ["pytest"],
        **extra,
    }
    return operations.create_task_bundle(payload).task_id


def test_the_lifecycle_graph_lives_in_the_store_as_rituals_and_relation_docs(lifecycle_desk: Path) -> None:
    from sldb.api import doc_exists

    store = lifecycle_desk / ".sldb"
    for ritual in ("ritual-execution", "ritual-testing", "ritual-closeout"):
        assert doc_exists(store, f"RitualDoc/{ritual}")
    for name in ("task_hands_to_testing", "task_hands_to_closeout", "task_completes"):
        assert doc_exists(store, f"RelationTypeDoc/type-{name}")
    edges = lifecycle.transitions_from(lifecycle_desk, "ritual-testing")
    assert [(e.relation_type, e.target, e.condition) for e in edges] == [
        ("task_hands_to_closeout", "ritual-closeout", "nonempty(validation)")
    ]
    closing = lifecycle.transitions_from(lifecycle_desk, "ritual-closeout")
    assert closing[0].target == "ritual-closeout" and closing[0].terminal, "completion is a self-loop"


def test_write_lifecycle_graph_is_idempotent(lifecycle_desk: Path) -> None:
    from deskops.operations import DeskopsOperations

    assert lifecycle.write_lifecycle_graph(lifecycle_desk, seeder=DeskopsOperations(lifecycle_desk)) == []
    assert _lifecycle_tree(lifecycle_desk) == _managed_templates(lifecycle.linked_rule_names(lifecycle_desk))


def test_the_seeds_declare_the_effects_of_each_transition_and_one_edge_per_ritual(lifecycle_desk: Path) -> None:
    """GO09: each RelationDoc carries `attributes.sets.status` and `terminal`; `task_completes` is the
    terminal one. One edge leaves each ritual, so the order sldb returns holding edges in decides
    nothing (k4, n3)."""
    from sldb.models.relation_doc import RelationDoc
    from sldb.runtime.validation import extract_model_data

    edges = {
        name: extract_model_data(
            RelationDoc, (lifecycle_desk / "desk" / "lifecycle" / f"{name}.md").read_text(encoding="utf-8")
        )
        for name in RELATION_DOCS
    }
    assert {name: edge["attributes"] for name, edge in edges.items()} == {
        "execution-task_hands_to_testing": {"sets": {"status": "active"}, "terminal": False},
        "testing-task_hands_to_closeout": {"sets": {"status": "ready_for_closeout"}, "terminal": False},
        "closeout-task_completes": {"sets": {"status": "closed"}, "terminal": True},
    }
    sources = [edge["source_id"] for edge in edges.values()]
    assert sorted(sources) == sorted(f"RitualDoc:{node}" for node in lifecycle.lifecycle_nodes())
    assert len(set(sources)) == len(sources), "one edge leaves each ritual"
    for node in lifecycle.lifecycle_nodes():
        assert len(lifecycle.transitions_from(lifecycle_desk, node)) == 1, node


def test_desk_update_apply_rewrites_a_relation_doc_without_attributes_and_then_changes_nothing(
    lifecycle_desk: Path,
) -> None:
    """A RelationDoc of the version before GO09 (no `attributes`) differs from the managed seed:
    `desk update` names it, `--apply` rewrites and reports it, and a second run changes nothing."""
    import re

    edge = lifecycle_desk / "desk" / "lifecycle" / "testing-task_hands_to_closeout.md"
    old_version = re.sub(r"^attributes:\n(?:  .*\n)+", "", edge.read_text(encoding="utf-8"), flags=re.M)
    edge.write_text(old_version, encoding="utf-8")
    assert (
        "attributes" not in edge.read_text(encoding="utf-8") and "relation_type: task_hands_to_closeout" in old_version
    )

    code, out = _run(["desk", "update", "--root", str(lifecycle_desk)])
    assert code == 1
    assert "- Lifecycle documents to rewrite: desk/lifecycle/testing-task_hands_to_closeout.md" in out

    code, out = _run(["desk", "update", "--root", str(lifecycle_desk), "--apply"])
    assert code == 0, out
    assert "Lifecycle graph: rewrote desk/lifecycle/testing-task_hands_to_closeout.md" in out
    assert edge.read_bytes() == (LIFECYCLE_TEMPLATES / edge.name).read_bytes()
    assert lifecycle.transitions_from(lifecycle_desk, "ritual-testing")[0].sets == {"status": "ready_for_closeout"}

    before = _lifecycle_tree(lifecycle_desk)
    code, out = _run(["desk", "update", "--root", str(lifecycle_desk), "--apply"])
    assert (code, out.strip()) == (0, "Desk is up to date.")
    assert _lifecycle_tree(lifecycle_desk) == before
    assert main(["doctor", "--root", str(lifecycle_desk)]) == 0


def test_a_desk_edge_whose_sets_differ_from_the_package_is_refused_before_the_write(lifecycle_desk: Path) -> None:
    """The effect is the edge's, but the task's lifecycle is checked against the package's edges
    (CC37 a1: ``desk update --apply`` restores a managed edge a desk changed). An edge edited
    through sldb's API to set another status makes ``advance`` refuse the transition before any
    write: since the advance/doctor task.debug (d2) the refusal is ``LifecycleSeedOutOfDate``,
    naming the edge and ``desk update --apply``, instead of the model's ValidationError. The task
    stays as it was; no seed of the package changes."""
    from sldb.api import save_document_payload
    from sldb.models.relation_doc import RelationDoc
    from sldb.runtime.validation import extract_model_data

    packaged_edge = DESK_DATA_PATH / "lifecycle" / "execution-task_hands_to_testing.md"
    packaged_before = packaged_edge.read_bytes()
    edge = lifecycle_desk / "desk" / "lifecycle" / "execution-task_hands_to_testing.md"
    payload = extract_model_data(RelationDoc, edge.read_text(encoding="utf-8"))
    payload["attributes"]["sets"]["status"] = "in_review"
    save_document_payload(
        lifecycle_desk / ".sldb",
        "RelationDoc",
        "execution-task_hands_to_testing",
        payload,
        pythonpath=package_pythonpath(),
    )

    operations = DeskopsOperations(lifecycle_desk)
    task_id = _task(operations, "Declared effect")  # the first desk operation scaffolds only what is missing
    accept_receipts(lifecycle_desk, task_id)
    with pytest.raises(lifecycle.LifecycleSeedOutOfDate) as excinfo:
        operations.advance_task(task_id)

    assert "does not set status active (attributes.sets.status is in_review)" in str(excinfo.value)
    assert "deskops desk update --apply" in str(excinfo.value)
    stored = doc_access.read_doc(lifecycle_desk / "desk" / "tasks" / f"{task_id}.md", TaskDoc)
    assert (stored["status"], stored["current_node"], stored["history"]) == ("draft", "ritual-execution", [])
    assert packaged_edge.read_bytes() == packaged_before
    assert "in_review" not in packaged_edge.read_text(encoding="utf-8")


def test_advance_walks_the_graph_and_sets_status_per_transition(lifecycle_desk: Path) -> None:
    operations = DeskopsOperations(lifecycle_desk)
    task_id = _task(operations, "Walk the graph")
    accept_receipts(lifecycle_desk, task_id)

    task, result = operations.advance_task(task_id)
    assert (task.current_node, task.status, result.progressed) == ("ritual-testing", "active", True)

    task, result = operations.advance_task(task_id)
    assert (task.current_node, task.status) == ("ritual-closeout", "ready_for_closeout")

    task, result = operations.advance_task(task_id)
    assert result.blocked and not result.progressed
    # Without the evidence receipts closeout verify writes, the type's closeout rule holds
    # task_completes back (CC33b) and the message names the rule and its clause.
    assert "rules/rule-closeout-task-code" in result.message, "the blocking rule is named"
    assert 'fact = "tests"' in result.message
    payload = doc_access.read_doc(lifecycle_desk / "desk" / "tasks" / f"{task_id}.md", TaskDoc)
    assert payload["history"] == ["task_hands_to_testing", "task_hands_to_closeout"]


def test_testing_gate_needs_validation(lifecycle_desk: Path) -> None:
    operations = DeskopsOperations(lifecycle_desk)
    task_id = _task(operations, "No validation", validation=[])
    accept_receipts(lifecycle_desk, task_id)
    operations.advance_task(task_id)

    task, result = operations.advance_task(task_id)

    assert result.blocked
    assert task.current_node == "ritual-testing"


def test_show_task_reports_the_gates_leaving_the_current_node(lifecycle_desk: Path) -> None:
    operations = DeskopsOperations(lifecycle_desk)
    task_id = _task(operations, "Show gates")
    accept_receipts(lifecycle_desk, task_id)
    operations.advance_task(task_id)

    _task_obj, gates = operations.show_task(task_id)

    assert gates == [
        {
            "relation_type": "task_hands_to_closeout",
            "target": "ritual-closeout",
            "condition": "nonempty(validation)",
            "holds": True,
        }
    ]


def test_advance_without_a_lifecycle_graph_says_how_to_get_one(tmp_path: Path) -> None:
    operations = DeskopsOperations(tmp_path)
    task_id = _task(operations, "No graph")

    with pytest.raises(lifecycle.LifecycleGraphMissing, match="deskops init"):
        operations.advance_task(task_id)


# ---------------------------------------------------------------- post-hooks of a transition
HOOKS_EDGE = "testing-task_hands_to_closeout"


def _declare_hooks(root: Path, hooks: object) -> None:
    """Put ``attributes.hooks`` on the testing edge through sldb, as a desk declares them."""
    import contextlib
    import io
    import json

    from sldb.cli import main as sldb_main

    attributes = {"sets": {"status": "ready_for_closeout"}, "terminal": False, "hooks": hooks}
    with contextlib.redirect_stdout(io.StringIO()):
        code = sldb_main(
            [
                "fields",
                "update",
                f"docs/RelationDoc/{HOOKS_EDGE}/attributes",
                json.dumps(attributes),
                "--store",
                str(root / ".sldb"),
            ]
        )
    assert code == 0


def _task_at_testing(root: Path) -> tuple[DeskopsOperations, str, Path]:
    operations = DeskopsOperations(root)
    task_id = _task(operations, "Hooks")
    accept_receipts(root, task_id)
    operations.advance_task(task_id)
    return operations, task_id, root / "desk" / "tasks" / f"{task_id}.md"


def _state(path: Path) -> dict[str, object]:
    payload = doc_access.read_doc(path, TaskDoc)
    return {key: payload.get(key) for key in ("status", "current_node", "history")}


def test_hooks_run_in_order_after_the_transition_with_env_and_leave_a_log(lifecycle_desk: Path) -> None:
    _declare_hooks(
        lifecycle_desk,
        [
            {
                "name": "first",
                "run": [
                    "sh",
                    "-c",
                    'echo "$DESKOPS_TASK_ID|$DESKOPS_TRANSITION|$DESKOPS_FROM_NODE|$DESKOPS_TO_NODE|$DESKOPS_ROOT" > '
                    "first.txt; pwd > cwd.txt",
                ],
            },
            {"name": "second", "run": ["sh", "-c", "test -f first.txt && echo said-out && echo said-err >&2"]},
        ],
    )
    operations, task_id, task_path = _task_at_testing(lifecycle_desk)

    task, result = operations.advance_task(task_id)

    assert result.progressed and task.current_node == "ritual-closeout"
    assert "current_node: ritual-closeout\n" in task_path.read_text(encoding="utf-8")
    root = lifecycle_desk.resolve()
    assert (
        root / "first.txt"
    ).read_text().strip() == f"{task_id}|task_hands_to_closeout|ritual-testing|ritual-closeout|{root}"
    assert (root / "cwd.txt").read_text().strip() == str(root)
    logs = list((root / "runs" / "hooks" / task_id).glob("task_hands_to_closeout-*.log"))
    assert len(logs) == 1
    assert __import__("re").fullmatch(r"task_hands_to_closeout-\d{8}T\d{6}Z\.log", logs[0].name)
    text = logs[0].read_text()
    assert text.index("== hook first") < text.index("== hook second")
    assert "result: exit 0" in text and "said-out" in text and "said-err" in text


def test_a_failing_hook_restores_the_task_stops_the_chain_and_advance_names_it(lifecycle_desk: Path) -> None:
    _declare_hooks(
        lifecycle_desk,
        [
            {"name": "boom", "run": ["sh", "-c", "echo partial; echo nope >&2; exit 3"]},
            {"name": "never", "run": ["sh", "-c", "echo x > never.txt"]},
        ],
    )
    operations, task_id, task_path = _task_at_testing(lifecycle_desk)
    before = _state(task_path)

    code, out = _run(["advance", "task", task_id, "--root", str(lifecycle_desk)])

    assert code == 1
    assert _state(task_path) == before
    assert not (lifecycle_desk / "never.txt").exists()
    line = next(item for item in out.splitlines() if item.startswith("Message: "))
    assert "error: [" in line and "hook 'boom'" in line and "codigo de salida 3" in line
    log = next((lifecycle_desk / "runs" / "hooks" / task_id).glob("*.log"))
    assert f"runs/hooks/{task_id}/{log.name}" in line
    assert "partial" in log.read_text() and "nope" in log.read_text()
    assert "Current node: ritual-testing" in out


def test_a_hook_that_exceeds_its_timeout_fails_with_the_timeout_in_place_of_the_code(lifecycle_desk: Path) -> None:
    _declare_hooks(lifecycle_desk, [{"name": "slow", "run": ["sleep", "5"], "timeout": 1}])
    operations, task_id, task_path = _task_at_testing(lifecycle_desk)
    before = _state(task_path)

    code, out = _run(["advance", "task", task_id, "--root", str(lifecycle_desk)])

    assert code == 1 and _state(task_path) == before
    assert "hook 'slow'" in out and "timeout tras 1 s" in out


@pytest.mark.parametrize(
    "hooks",
    [
        [{"run": ["true"]}],
        [{"name": "n"}],
        [{"name": "n", "run": "true"}],
        [{"name": "n", "run": ["true", 3]}],
        [{"name": "n", "run": ["true"], "timeout": 0}],
        [{"name": "n", "run": ["true"], "timeout": "5"}],
    ],
)
def test_a_malformed_hook_entry_fails_advance_before_persisting_and_names_the_relation_doc(
    lifecycle_desk: Path, hooks: object
) -> None:
    import contextlib
    import io

    _declare_hooks(lifecycle_desk, hooks)
    operations, task_id, task_path = _task_at_testing(lifecycle_desk)
    before = task_path.read_bytes()

    err = io.StringIO()
    with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
        code = main(["advance", "task", task_id, "--root", str(lifecycle_desk)])

    assert code == 1
    assert task_path.read_bytes() == before
    assert f"desk/lifecycle/{HOOKS_EDGE}.md" in err.getvalue()
    assert not (lifecycle_desk / "runs" / "hooks").exists()


def test_desk_update_keeps_the_hooks_doctor_does_not_report_them_and_next_and_show_list_them(
    lifecycle_desk: Path,
) -> None:
    hooks = [
        {"name": "b-second", "run": ["true"]},
        {"name": "a-first", "run": ["sh", "-c", "exit 0"], "timeout": 9},
    ]
    _declare_hooks(lifecycle_desk, hooks)
    operations, task_id, _task_path = _task_at_testing(lifecycle_desk)
    edge = lifecycle_desk / "desk" / "lifecycle" / f"{HOOKS_EDGE}.md"

    code, out = _run(["doctor", "--root", str(lifecycle_desk)])
    assert "lifecycle seed out of date" not in out, out

    # The package seed changes under the hooks: the rewrite copies the desk's list whole, in order.
    edge.write_text(
        edge.read_text(encoding="utf-8").replace("status: ready_for_closeout", "status: active"), encoding="utf-8"
    )
    code, out = _run(["desk", "update", "--apply", "--root", str(lifecycle_desk)])
    assert code == 0, out
    assert f"rewrote desk/lifecycle/{HOOKS_EDGE}.md" in out
    assert lifecycle.parse_hooks(lifecycle.hooks_from_text(edge.read_text(encoding="utf-8")), HOOKS_EDGE) == (
        lifecycle.Hook("b-second", ("true",), 300),
        lifecycle.Hook("a-first", ("sh", "-c", "exit 0"), 9),
    )
    assert "status: ready_for_closeout" in edge.read_text(encoding="utf-8")

    code, out = _run(["doctor", "--root", str(lifecycle_desk)])
    assert "lifecycle seed out of date" not in out, out

    code, out = _run(["next", task_id, "--root", str(lifecycle_desk)])
    assert "Post-hooks:\n- task_hands_to_closeout:\n  - b-second: true\n  - a-first: sh -c exit 0\n" in out
    _task_obj, gates = operations.show_task(task_id)
    assert [h["name"] for h in gates[0]["hooks"]] == ["b-second", "a-first"]
    code, out = _run(["show", "task", task_id, "--root", str(lifecycle_desk)])
    assert "post-hook b-second: true" in out


def test_the_package_seeds_declare_no_hooks() -> None:
    for path in LIFECYCLE_TEMPLATES.glob("*.md"):
        assert lifecycle.hooks_from_text(path.read_text(encoding="utf-8")) is None, path.name


# ---------------------------------------------------------------- the manual return, testing -> execution
BACK_EDGE = "testing-task_returns_to_execution"


def _run_both(argv: list[str]) -> tuple[int, str, str]:
    import contextlib
    import io

    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


def test_the_return_edge_is_seeded_manual_and_the_normal_advance_never_takes_it(lifecycle_desk: Path) -> None:
    from sldb.api import doc_exists

    assert doc_exists(lifecycle_desk / ".sldb", f"RelationDoc/{BACK_EDGE}")
    assert doc_exists(lifecycle_desk / ".sldb", "RelationTypeDoc/type-task_returns_to_execution")
    back = lifecycle.transitions_from(lifecycle_desk, "ritual-testing", manual=True)
    # The return edge is the only non-terminal manual edge; the alternative closes are
    # manual terminal edges of the same node, taken only by their closeout route.
    returns = [t for t in back if not t.terminal]
    assert [(t.relation_type, t.target, t.condition, t.terminal, t.manual) for t in returns] == [
        ("task_returns_to_execution", "ritual-execution", "", False, True)
    ]
    assert returns[0].sets == {"status": "active"}
    assert {t.relation_type for t in back if t.terminal} == {"superseded", "resolved-by", "legacy-resolved"}
    assert [t.relation_type for t in lifecycle.transitions_from(lifecycle_desk, "ritual-testing")] == [
        "task_hands_to_closeout"
    ]

    operations, task_id, task_path = _task_at_testing(lifecycle_desk)
    task, result = operations.advance_task(task_id)
    assert result.progressed and task.current_node == "ritual-closeout"
    assert _state(task_path)["history"] == ["task_hands_to_testing", "task_hands_to_closeout"]


def test_advance_back_returns_the_task_to_execution_with_the_reason_in_history(lifecycle_desk: Path) -> None:
    operations, task_id, task_path = _task_at_testing(lifecycle_desk)

    code, out, _ = _run_both(
        [
            "advance",
            "task",
            task_id,
            "--back",
            "--reason",
            "bloqueado: falta una decision",
            "--root",
            str(lifecycle_desk),
        ]
    )

    assert code == 0 and "Current node: ritual-execution" in out and "Status: active" in out
    state = _state(task_path)
    assert state["status"] == "active" and state["current_node"] == "ritual-execution"
    assert state["history"] == ["task_hands_to_testing", "task_returns_to_execution: bloqueado: falta una decision"]
    # the entry is a valid lifecycle state: the task goes forward again
    code, out, _ = _run_both(["advance", "task", task_id, "--root", str(lifecycle_desk)])
    assert code == 0 and "Current node: ritual-testing" in out


def test_advance_back_usage_errors_exit_2_and_a_node_without_manual_edge_is_blocked(lifecycle_desk: Path) -> None:
    operations, task_id, task_path = _task_at_testing(lifecycle_desk)
    before = _state(task_path)
    root = str(lifecycle_desk)

    code, _, err = _run_both(["advance", "task", task_id, "--back", "--root", root])
    assert code == 2 and "--reason" in err
    code, _, err = _run_both(["advance", "task", task_id, "--back", "--reason", "   ", "--root", root])
    assert code == 2 and "--reason" in err
    code, _, err = _run_both(["advance", "task", task_id, "--reason", "x", "--root", root])
    assert code == 2 and "--back" in err
    assert _state(task_path) == before

    operations.advance_task(task_id)  # now at ritual-closeout: no manual edge leaves it
    before = _state(task_path)
    code, out, _ = _run_both(["advance", "task", task_id, "--back", "--reason", "x", "--root", root])
    assert code == 1
    assert "Message: no hay transicion de vuelta desde ritual-closeout" in out
    assert _state(task_path) == before


def test_a_post_hook_declared_on_the_return_edge_runs(lifecycle_desk: Path) -> None:
    import contextlib
    import io
    import json

    from sldb.cli import main as sldb_main

    marker = lifecycle_desk / "vuelta.txt"
    attributes = {
        "sets": {"status": "active"},
        "terminal": False,
        "manual": True,
        "hooks": [{"name": "vuelta", "run": ["sh", "-c", f"echo vuelta > {marker}"]}],
    }
    with contextlib.redirect_stdout(io.StringIO()):
        code = sldb_main(
            [
                "fields",
                "update",
                f"docs/RelationDoc/{BACK_EDGE}/attributes",
                json.dumps(attributes),
                "--store",
                str(lifecycle_desk / ".sldb"),
            ]
        )
    assert code == 0
    operations, task_id, _ = _task_at_testing(lifecycle_desk)

    code, _, _ = _run_both(["advance", "task", task_id, "--back", "--reason", "x", "--root", str(lifecycle_desk)])

    assert code == 0 and marker.read_text().strip() == "vuelta"
