"""CC33b: the closeout gate of each task type is a ``RuleDoc`` over the ``task_completes`` edge.

``deskops/data/rules/rule-closeout-task-<type>.md`` (managed seeds written to
``desk/lifecycle/`` by ``deskops desk update --apply``) are ``on_transition`` rules read at
``ritual-closeout`` that ask for the evidence receipts ``deskops closeout verify`` writes
(CC33a), accepted and with an intact anchor on the task's contract. ``closeout commit`` writes
no receipt: it evaluates the rule (b2). The producers read exactly the kinds the rules ask
for (c3); this file checks that agreement, the edge the rule blocks (G_CONSUMER), the
exempt link receipt (b3), the added kinds that only alert (c5) and the two ``on_write`` alerts.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
import yaml
from closeout_desk import RECEIPT_ATOM, evidence_receipts, git, receipt_desk, run_cli

from deskops.core import lifecycle
from deskops.core.models.task_types import TASK_TYPE_MODELS, closeout_evidence_kinds
from deskops.core.paths import data_path, package_pythonpath
from deskops.operations import DeskopsOperations

RULES = data_path("data", "rules")
EVIDENCE_CLAUSE = re.compile(
    r'any\(\^subject: kind = "evidence" and fact = "(\w+)" and anchor_state = "intact" and verdict = "accepted"\)'
)
LINK_CLAUSE = (
    r'\(any\(\^subject: kind = "evidence" and fact = "atom" and anchor_state = "intact" and verdict = "accepted"\)'
    r' or any\(\^subject: kind = "evidence" and fact = "materialization" and anchor_state = "intact" and verdict = '
    r'"accepted"\)\)'
)
GOLDENS_CLAUSE = 'any(^subject: kind = "goldens" and anchor_state = "intact" and verdict = "accepted")'


def _rule(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8").split("---", 2)[1])


def _closeout_rules() -> dict[str, dict]:
    return {path.stem: _rule(path) for path in sorted(RULES.glob("rule-closeout-task-*.md"))}


# ------------------------------------------------------------------ c3: table against the rules
def test_each_type_has_one_closeout_rule_on_the_closeout_node() -> None:
    rules = _closeout_rules()
    assert sorted(rules) == sorted(f"rule-closeout-{name.replace('.', '-')}" for name in TASK_TYPE_MODELS)
    for name, model in TASK_TYPE_MODELS.items():
        rule = rules[f"rule-closeout-{name.replace('.', '-')}"]
        assert rule["subject"] == f"model <= {model.__name__}"
        # task_completes leaves ritual-closeout (its source_id), so the rule reads the task there.
        assert rule["where"] == 'current_node = "ritual-closeout"'
        assert rule["moment"] == "on_transition" and rule["severity"] == "error"
        assert name in rule["message"]


def test_the_rules_ask_for_exactly_the_kinds_verify_checks() -> None:
    """Per type, the clauses of every closeout rule whose family holds it (refactor inherits
    task.code's), plus the implicit-code rule for a typeless task, are exactly the kinds
    ``closeout_evidence_kinds`` derives for the producers; atom|materialization is one
    ``or`` of two ``any``."""
    from deskops.core.models import TaskDoc

    rules = _closeout_rules()
    rules["rule-closeout-implicit-code"] = _rule(RULES / "rule-closeout-implicit-code.md")
    for name, model in [*TASK_TYPE_MODELS.items(), ("typeless", TaskDoc)]:
        conditions = [
            rule["condition"]
            for rule_name, rule in rules.items()
            if (model is TaskDoc or rule_name != "rule-closeout-implicit-code")
            and any(cls.__name__ == rule["subject"].removeprefix("model <= ") for cls in model.__mro__)
        ]
        kinds: list[str] = []
        for condition in conditions:
            kinds += EVIDENCE_CLAUSE.findall(condition)
            if GOLDENS_CLAUSE in condition:
                kinds.append("goldens")
            if 'fact = "atom"' in condition:
                # atom|materialization is one parenthesized `or` of the two receipts.
                assert re.search(LINK_CLAUSE, condition), condition
        assert sorted(kinds) == sorted(closeout_evidence_kinds(model) or ()), name


def test_the_edge_condition_no_longer_reads_a_fact() -> None:
    edge = _rule(data_path("data", "lifecycle", "closeout-task_completes.md"))
    assert edge["condition"] == 'status = "ready_for_closeout"'


# ------------------------------------------------------------------ seeds
def test_desk_update_writes_the_closeout_rules_and_a_second_run_changes_nothing(lifecycle_desk: Path) -> None:
    # A desk whose linked package store applies a closeout rule gets no local copy of it
    # (and `desk update` retires one it still carries); a desk with no such link keeps
    # its seeded copies. Either way a second run changes nothing.
    root = lifecycle_desk
    from deskops.operations import DeskopsOperations

    linked = lifecycle.linked_rule_names(root)
    for path in RULES.glob("rule-closeout-*.md"):
        written = root / "desk" / "lifecycle" / path.name
        if path.stem in linked:
            assert not written.exists(), path.name
        else:
            assert written.read_text(encoding="utf-8") == path.read_text(encoding="utf-8")
    assert lifecycle.write_lifecycle_graph(root, seeder=DeskopsOperations(root)) == []


# ------------------------------------------------------------------ G_CONSUMER: the edge the rule blocks
def _at_closeout(root: Path, task_id: str) -> dict:
    """The task's payload as the edge reads it at ritual-closeout (what advance gets there)."""
    from deskops.core import doc_access
    from deskops.core.models import TaskDoc

    payload = doc_access.read_doc(root / "desk" / "tasks" / f"{task_id}.md", TaskDoc)
    return {**payload, "current_node": "ritual-closeout", "status": "ready_for_closeout"}


def _blocked(root: Path, task_id: str) -> list[lifecycle.Transition]:
    document = lifecycle.task_document(root, root / "desk" / "tasks" / f"{task_id}.md")
    assert document is not None
    return lifecycle.transitions_blocked(root, "ritual-closeout", _at_closeout(root, task_id), document)


def test_without_an_accepted_commit_receipt_task_completes_is_blocked_on_the_commit_clause(
    lifecycle_desk: Path,
) -> None:
    root = lifecycle_desk
    task_id = receipt_desk(root, with_commit=False)
    code, _ = run_cli(["closeout", "verify", "--task", task_id, "--root", str(root)])
    assert code == 1
    assert evidence_receipts(root, task_id)["evidence-commit-1"]["verdict"] == "rejected"

    blocked = _blocked(root, task_id)
    assert [t.relation_type for t in blocked] == ["task_completes"]
    errors = [f for f in blocked[0].findings if f["level"] == "error"]
    assert errors and all(f["code"] == "rules/rule-closeout-task-code" for f in errors)
    assert any('fact = "commit"' in f["what"] for f in errors), errors


def test_with_every_receipt_the_edge_holds_and_editing_the_goal_blocks_it_again(lifecycle_desk: Path) -> None:
    root = lifecycle_desk
    task_id = receipt_desk(root)
    code, _ = run_cli(["closeout", "verify", "--task", task_id, "--root", str(root)])
    assert code == 0
    assert _blocked(root, task_id) == []
    document = lifecycle.task_document(root, root / "desk" / "tasks" / f"{task_id}.md")
    holding = lifecycle.transitions_holding(root, "ritual-closeout", _at_closeout(root, task_id), document)
    assert [t.relation_type for t in holding] == ["task_completes"]

    code, out = run_cli(["edit", "task", task_id, "goal", "a different goal", "--root", str(root)])
    assert code == 0, out
    blocked = _blocked(root, task_id)
    assert [t.relation_type for t in blocked] == ["task_completes"]
    assert any('anchor_state = "intact"' in f["what"] for f in blocked[0].findings)


# ------------------------------------------------------------------ closeout commit (b2)
def _route(root: Path, task_id: str) -> None:
    from deskops.core import doc_access
    from deskops.core.models import BoardDoc

    board = root / "desk" / "tasks" / "Board.md"
    payload = doc_access.read_doc(board, BoardDoc)
    rel = f"desk/tasks/{task_id}.md"
    if rel not in (payload.get("tasks") or []):
        payload["tasks"] = [*(payload.get("tasks") or []), rel]
        doc_access.write_doc(root, board, BoardDoc, payload)


def _advance_to_closeout(root: Path, task_id: str) -> None:
    """Deja la tarea en ritual-closeout tomando task_hands_to_closeout, como pide el flujo."""
    from activation_receipts import accept_receipts

    accept_receipts(root, task_id)
    for _ in range(2):  # execution -> testing -> closeout (task_hands_to_closeout)
        code, out = run_cli(["advance", "task", task_id, "--root", str(root)])
        assert code == 0, out


def test_closeout_commit_writes_no_receipt_and_blocks_until_verify_wrote_them(lifecycle_desk: Path) -> None:
    root = lifecycle_desk
    task_id = receipt_desk(root)
    _route(root, task_id)
    _advance_to_closeout(root, task_id)
    before = git(root, "rev-parse", "HEAD")

    code, out = run_cli(
        ["closeout", "commit", "--task", task_id, "--no-run", "--reason", "rule test", "--root", str(root)]
    )
    assert code == 1, out
    assert f"Closeout gate blocked {task_id}; the closing commit was not made." in out
    assert "[rules/rule-closeout-task-code]" in out and 'fact = "tests"' in out
    assert f"Run 'deskops closeout verify --task {task_id}'" in out
    assert not list((root / "desk" / "reviews" / task_id).glob("evidence-*.md")), "closeout commit writes no receipt"
    assert git(root, "rev-parse", "HEAD") == before

    code, _ = run_cli(["closeout", "verify", "--task", task_id, "--root", str(root)])
    assert code == 0
    code, out = run_cli(
        [
            "closeout",
            "commit",
            "--task",
            task_id,
            "--no-run",
            "--reason",
            "rule test",
            "--paths",
            "desk",
            "--root",
            str(root),
        ]
    )
    assert code == 0, out
    assert "Closeout gate: esta tarea declaró tests, commit, atom|materialization" in out
    assert not (root / "desk" / "tasks" / f"{task_id}.md").exists()


# ------------------------------------------------------------------ b3: exempt link receipt
def test_an_exempt_link_gate_writes_an_accepted_atom_receipt_naming_why(lifecycle_desk: Path) -> None:
    root = lifecycle_desk
    test_file = root / "tests" / "test_feature.py"
    test_file.parent.mkdir(parents=True, exist_ok=True)
    test_file.write_text("def test_feature() -> None:\n    assert True\n", encoding="utf-8")
    git(root, "add", "--", "tests/test_feature.py")
    git(root, "commit", "-q", "-m", "feature")
    task_id = (
        DeskopsOperations(root)
        .create_task_bundle(
            {
                "title": "Exempt",
                "goal": "g",
                "scope": "s",
                "implementation_path": "i",
                "done_when": "d",
                "validation": ["pytest"],
                "task_type": "task.code",
            }
        )
        .task_id
    )
    references = ["tests/test_feature.py", git(root, "rev-parse", "HEAD")]
    code, out = run_cli(["edit", "task", task_id, "references", json.dumps(references), "--root", str(root)])
    assert code == 0, out

    code, out = run_cli(["closeout", "verify", "--task", task_id, "--root", str(root)])
    report = json.loads(out)
    assert code == 0 and report["ok"], report
    assert "atom|materialization (exento: sin atoms locales)" in report["found"]
    atom = evidence_receipts(root, task_id)["evidence-atom-1"]
    assert atom["verdict"] == "accepted"
    assert atom["value"] == "exempt: knowledge-coverage-exempt: no local atom documents"
    assert _blocked(root, task_id) == []


# ------------------------------------------------------------------ c5: --evidence only adds
def test_an_added_kind_that_fails_alerts_and_writes_its_receipt_but_does_not_block(lifecycle_desk: Path) -> None:
    root = lifecycle_desk
    reference_task = receipt_desk(root)  # an atom, a test and a HEAD commit to reference
    task_id = (
        DeskopsOperations(root)
        .create_task_bundle(
            {
                "title": "Added kind",
                "goal": "g",
                "scope": "s",
                "implementation_path": "i",
                "done_when": "d",
                "validation": ["pytest"],
                "task_type": "task.code",
                "closeout_evidence": ["tests", "commit", "atom", "materialization", "external"],
            }
        )
        .task_id
    )
    from deskops.core import doc_access
    from deskops.core.models import TaskDoc

    references = doc_access.read_doc(root / "desk" / "tasks" / f"{reference_task}.md", TaskDoc)["references"]
    code, out = run_cli(["edit", "task", task_id, "references", json.dumps(references), "--root", str(root)])
    assert code == 0, out
    code, out = run_cli(["closeout", "verify", "--task", task_id, "--root", str(root)])
    report = json.loads(out)
    assert code == 0 and report["ok"], report
    assert report["declared"] == ["tests", "commit", "atom", "materialization", "external"]
    assert "added_closeout_evidence_not_verified" in {alert["code"] for alert in report["alerts"]}
    assert evidence_receipts(root, task_id)["evidence-external-1"]["verdict"] == "rejected"
    assert _blocked(root, task_id) == []


# ------------------------------------------------------------------ b7: field rules as on_write alerts
@pytest.mark.parametrize(
    "rule,good,bad",
    [
        (
            "rule-closeout-alert-implicit-code",
            {"task_type": "task.code"},
            {"task_type": "", "closeout_evidence": []},
        ),
        (
            "rule-closeout-alert-pill-graduation",
            {"pills": []},
            {"pills": ["desk/contexts/pill-x.md"], "references": []},
        ),
    ],
)
def test_the_field_alerts_hold_on_a_good_payload_and_fail_on_a_bad_one(rule: str, good: dict, bad: dict) -> None:
    from sldb.api import where_matches

    spec = _rule(RULES / f"{rule}.md")
    assert spec["moment"] == "on_write" and spec["severity"] == "alert"
    assert spec["subject"] == "model <= TaskDoc"
    assert where_matches(spec["condition"], good)
    assert not where_matches(spec["condition"], bad)


def test_the_pill_graduation_alert_follows_the_reference_to_an_atom(lifecycle_desk: Path) -> None:
    from sldb.api import rules_explain

    root = lifecycle_desk
    rule_ref = (
        "deskops:RuleDoc:rule-closeout-alert-pill-graduation"
        if "rule-closeout-alert-pill-graduation" in lifecycle.linked_rule_names(root)
        else "RuleDoc:rule-closeout-alert-pill-graduation"
    )
    task_id = receipt_desk(root)
    # The rule follows the references sldb resolves to a document: the atom's path (a bare
    # atom id is not a reference the store resolves; see the report's sldb hypotheses).
    code, out = run_cli(
        ["edit", "task", task_id, "references", json.dumps([f"desk/atoms/{RECEIPT_ATOM}.md"]), "--root", str(root)]
    )
    assert code == 0, out
    pill = DeskopsOperations(root).create_artifact(
        "artifact.pill",
        {
            "title": "Graduated pill",
            "summary": "s",
            "what": "w",
            "why": "y",
            "when": "n",
            "where": "h",
            "how": "o",
            "how_not": "x",
        },
    )
    DeskopsOperations(root).bind_pill_to_task(task_id, pill.doc_id)
    explained = rules_explain(
        root / ".sldb",
        rule_ref,
        f"TaskCodeDoc:{task_id}",
        pythonpath=package_pythonpath(),
    )
    assert explained["finding"]["holds"] == "true", explained
    references = ["tests/test_feature.py"]
    code, out = run_cli(["edit", "task", task_id, "references", json.dumps(references), "--root", str(root)])
    assert code == 0, out
    explained = rules_explain(
        root / ".sldb",
        rule_ref,
        f"TaskCodeDoc:{task_id}",
        pythonpath=package_pythonpath(),
    )
    assert explained["finding"]["holds"] == "false", explained
