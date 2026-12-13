"""CC33a: ``deskops closeout verify`` writes one pinned evidence receipt per declared kind.

Each receipt is a ``ReviewDoc`` kind ``evidence`` (``fact``, ``value``, ``verdict`` accepted or
rejected by the producer verify already runs) anchored on the task's contract. A repeated
verify without changes writes nothing; an edited contract leaves the receipts ``changed`` and
the next verify writes new ones. The envelope verify prints is the one it printed before.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from closeout_desk import RECEIPT_ATOM, RECEIPT_TEST_FILE, evidence_receipts, git, receipt_desk, run_cli

from deskops.core.paths import package_pythonpath
from deskops.operations import DeskopsOperations


def _verify(root: Path, task_id: str) -> tuple[int, dict]:
    code, out = run_cli(["closeout", "verify", "--task", task_id, "--root", str(root)])
    return code, json.loads(out)


def _not_intact(root: Path) -> dict[str, str]:
    from sldb.api.anchors.check_doc_anchors import check_doc_anchors

    findings = check_doc_anchors(root / ".sldb", pythonpath=package_pythonpath())
    return {finding.subject.rsplit(":", 1)[-1]: finding.code for finding in findings}


def test_verify_writes_three_accepted_pinned_receipts_and_the_same_envelope(lifecycle_desk: Path) -> None:
    root = lifecycle_desk
    task_id = receipt_desk(root)
    before = DeskopsOperations(root).verify_task_closeout(task_id)
    assert not (root / "desk" / "reviews" / task_id).exists(), "the read-only call writes no receipt"

    code, report = _verify(root, task_id)
    assert code == 0
    assert report == before

    receipts = evidence_receipts(root, task_id)
    assert sorted(receipts) == ["evidence-atom-1", "evidence-commit-1", "evidence-tests-1"]
    for name, receipt in receipts.items():
        assert receipt["kind"] == "evidence" and receipt["verdict"] == "accepted", name
        assert receipt["engine"] == "deskops-closeout"
        assert receipt["subject"].startswith(f"doc:TaskCodeDoc:{task_id}@sha256:"), receipt["subject"]
        assert receipt["id"] == f"review-{task_id}-{name}"
        assert receipt["reason"] == f"verified: {receipt['fact']} {receipt['value']}"
    head = git(root, "rev-parse", "HEAD")
    assert receipts["evidence-commit-1"]["value"] == head
    assert receipts["evidence-atom-1"]["value"] == RECEIPT_ATOM
    assert receipts["evidence-tests-1"]["value"] == RECEIPT_TEST_FILE
    file_sha = hashlib.sha256((root / RECEIPT_TEST_FILE).read_bytes()).hexdigest()
    expected = hashlib.sha256(f"tests\n{RECEIPT_TEST_FILE}\n{RECEIPT_TEST_FILE}\n{file_sha}\n".encode()).hexdigest()
    assert receipts["evidence-tests-1"]["input_sha256"] == expected
    assert receipts["evidence-commit-1"]["input_sha256"] == hashlib.sha256(f"commit\n{head}\n".encode()).hexdigest()
    assert not set(_not_intact(root)) & {receipt["id"] for receipt in receipts.values()}


def test_without_a_commit_the_commit_receipt_is_rejected(lifecycle_desk: Path) -> None:
    root = lifecycle_desk
    task_id = receipt_desk(root, with_commit=False)
    code, report = _verify(root, task_id)
    assert code == 1 and report["ok"] is False
    receipts = evidence_receipts(root, task_id)
    commit = receipts["evidence-commit-1"]
    assert commit["verdict"] == "rejected"
    assert commit["reason"] == "No resolvable commit reference found."
    assert commit["value"] == ""
    assert receipts["evidence-tests-1"]["verdict"] == "accepted"
    assert receipts["evidence-atom-1"]["verdict"] == "accepted"


def test_a_second_verify_without_changes_writes_no_receipt(lifecycle_desk: Path) -> None:
    root = lifecycle_desk
    task_id = receipt_desk(root)
    _verify(root, task_id)
    first = evidence_receipts(root, task_id)
    _, report = _verify(root, task_id)
    assert report["ok"] is True
    assert evidence_receipts(root, task_id) == first


def test_editing_the_goal_leaves_the_receipts_changed_and_verify_writes_new_ones(lifecycle_desk: Path) -> None:
    root = lifecycle_desk
    task_id = receipt_desk(root)
    _verify(root, task_id)
    first = evidence_receipts(root, task_id)
    code, out = run_cli(["edit", "task", task_id, "goal", "a different goal", "--root", str(root)])
    assert code == 0, out

    states = _not_intact(root)
    for receipt in first.values():
        assert states.get(receipt["id"]) == "anchors/doc_changed", receipt["id"]

    _verify(root, task_id)
    after = evidence_receipts(root, task_id)
    assert sorted(after) == sorted([*first, "evidence-atom-2", "evidence-commit-2", "evidence-tests-2"])
    for name, receipt in first.items():
        assert after[name] == receipt, "the old receipt stays as it was"
        renewed = after[name[:-1] + "2"]
        assert renewed["input_sha256"] == receipt["input_sha256"]
        assert renewed["subject"] != receipt["subject"]
    assert not set(_not_intact(root)) & {after[name]["id"] for name in after if name.endswith("-2")}


def test_verify_without_a_store_writes_no_receipt(tmp_path: Path) -> None:
    root = tmp_path / "bare"
    (root / "desk" / "tasks").mkdir(parents=True)
    git(root, "init", "-q")
    ops = DeskopsOperations(root)
    assert ops.closure._write_evidence_receipts(root / "desk" / "tasks" / "task-x.md", "task-x", ["tests"], {}) == []
    assert not (root / "desk" / "reviews").exists()
