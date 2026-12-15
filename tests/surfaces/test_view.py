"""deskops view: board and task are sldb ViewDocs evaluated by run_view (CC34), drawer, inbox
and agents read what is not in the store; all over real temporary desks."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from deskops.operations import DeskopsOperations
from deskops.surfaces.cli.commands.view import (
    ViewError,
    board_view,
    drawer_view,
    inbox_view,
    project,
    run_view,
    task_view,
)
from deskops.surfaces.cli.main import main
from deskops.surfaces.view.desk_agents import agents_view
from sldb import api
from tests.view_desk import VIEWS_DIR, build_view_desk

REPO = Path(__file__).resolve().parents[2]


def _tree_hash(root: Path) -> str:
    digest = hashlib.sha256()
    for path in sorted(p for p in root.rglob("*") if p.is_file() and ".git" not in p.relative_to(root).parts):
        digest.update(path.relative_to(root).as_posix().encode() + b"\0" + path.read_bytes())
    return digest.hexdigest()


def _cli_json(capsys: pytest.CaptureFixture[str], *argv: str) -> dict:
    capsys.readouterr()
    assert main(list(argv)) == 0
    return json.loads(capsys.readouterr().out)


@pytest.fixture
def desk(lifecycle_desk: Path, monkeypatch: pytest.MonkeyPatch) -> dict:
    ids = build_view_desk(lifecycle_desk, monkeypatch)
    return {"root": lifecycle_desk, "ops": DeskopsOperations(lifecycle_desk), **ids}


def test_the_seed_viewdocs_are_board_and_task_and_list_in_the_store(desk: dict) -> None:
    assert sorted(p.stem for p in VIEWS_DIR.glob("*.md")) == ["board", "drawer", "inbox", "task"]
    listed = {view["name"]: view for view in api.list_views(desk["root"] / ".sldb")}
    assert listed["board"]["sections"] == ["board", "tasks", "pills", "atoms", "evidence"]
    assert listed["task"]["sections"] == ["board", "task", "pills", "atoms"]
    assert [param["name"] for param in listed["task"]["params"]] == ["id"]
    assert listed["drawer"]["sections"] == ["tasks"] and listed["inbox"]["sections"] == ["notes"]


def test_board_groups_by_current_node_in_spec_order_and_gates_are_show_task(desk: dict) -> None:
    view = board_view(desk["root"])
    assert [column["node"] for column in view["columns"]] == ["ritual-execution", "ritual-testing", "ritual-closeout"]
    by_node = {column["node"]: [card["id"] for card in column["tasks"]] for column in view["columns"]}
    assert by_node == {
        "ritual-execution": [desk["execution"]],
        "ritual-testing": [desk["testing"]],
        "ritual-closeout": [desk["closeout"]],
    }
    groups = run_view(desk["root"], "board")["sections"]["tasks"]["groups"]
    assert [(group["value"], [row["name"] for row in group["rows"]]) for group in groups] == list(by_node.items())
    for column in view["columns"]:
        for card in column["tasks"]:
            _, gates = desk["ops"].show_task(card["id"])
            assert card["gates"] == gates and card["gates_total"] == len(gates)
            report = desk["ops"].verify_task_closeout(card["id"])
            assert card["closeout"]["declared"] == report["declared"]


def test_a_board_card_counts_the_evidence_receipts_the_closeout_rule_reads(
    desk: dict, capsys: pytest.CaptureFixture[str]
) -> None:
    """The card's closeout is the task's accepted, intact ``evidence`` receipts, not a run of the
    fact producers: before ``closeout verify`` writes them nothing holds, afterwards each fact it
    verified holds with its receipt; the task view keeps the producers' preview."""

    def tests_gate() -> dict:
        card = next(
            card
            for column in board_view(desk["root"])["columns"]
            for card in column["tasks"]
            if card["id"] == desk["closeout"]
        )
        return next(item for item in card["closeout"]["evidence"] if item["gate"] == "tests")

    (desk["root"] / "tests").mkdir(exist_ok=True)
    (desk["root"] / "tests" / "test_x.py").write_text("def test_x():\n    pass\n", encoding="utf-8")
    assert tests_gate()["state"] == "failing" and tests_gate()["evidence"] == []
    preview = task_view(desk["root"], desk["closeout"])["task"]["closeout"]
    assert any(item["gate"] == "tests" and item["state"] == "holds" for item in preview["evidence"])

    assert main(["closeout", "verify", "--root", str(desk["root"]), "--task", desk["closeout"]]) in (0, 1)
    capsys.readouterr()
    gate = tests_gate()
    assert gate["state"] == "holds" and gate["evidence"] and gate["evidence"][0].startswith("review-")


def test_a_gate_with_an_error_finding_does_not_hold(
    lifecycle_desk: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A task.code without receipts: the activation rule gives an error finding on the gate
    leaving ritual-execution (empty condition), so the gate does not hold; the finding stays."""
    monkeypatch.chdir(lifecycle_desk)
    ops = DeskopsOperations(lifecycle_desk)
    payload = {
        "title": "No receipts",
        "goal": "g",
        "scope": "s",
        "implementation_path": "i",
        "done_when": "d",
        "validation": ["pytest -q tests/test_x.py"],
        "task_type": "code",
    }
    task_id = ops.create_task_bundle(payload).task_id
    _, gates = ops.show_task(task_id)
    gate = next(g for g in gates if g["target"] == "ritual-testing")
    assert gate["condition"] == ""
    assert any(f["level"] == "error" and f["code"] == "rules/rule-activation-task-code" for f in gate["findings"])
    assert gate["holds"] is False
    from tests.view_desk import install_views

    install_views(lifecycle_desk)
    view = _cli_json(capsys, "view", "task", task_id, "--root", str(lifecycle_desk), "--format", "json")
    for card_gate in view["task"]["gates"]:
        assert card_gate["holds"] is not any(f["level"] == "error" for f in card_gate.get("findings", []))
    assert view["task"]["gates_holding"] == 0


def test_unresolvable_pill_and_atom_go_to_errors_not_to_the_card(desk: dict) -> None:
    view = board_view(desk["root"])
    cards = {card["id"]: card for column in view["columns"] for card in column["tasks"]}
    first, second = cards[desk["execution"]], cards[desk["testing"]]
    assert [(p["id"], p["title"]) for p in first["pills"]] == [(desk["pill"], "Guardrail: view pill")]
    assert [a["id"] for a in first["atoms"]] == [desk["atom"]]
    assert second["pills"] == [] and second["atoms"] == []
    references = {item["reference"]: item.get("task") for item in view["errors"]}
    assert references["pill-does-not-exist"] == desk["testing"]
    assert references["atom-does-not-exist"] == desk["testing"]


def test_project_of_the_run_view_result_is_the_cli_payload(desk: dict, capsys: pytest.CaptureFixture[str]) -> None:
    """c6: what graph_ui gets from GET /views/<view> (run_view) projects to `deskops view`."""
    root = desk["root"]
    assert project("board", run_view(root, "board"), root) == _cli_json(
        capsys, "view", "board", "--root", str(root), "--format", "json"
    )
    task = _cli_json(capsys, "view", "task", desk["execution"], "--root", str(root), "--format", "json")
    assert project("task", run_view(root, "task", {"id": desk["execution"]}), root) == task


def test_task_revision_is_the_etag_of_the_task_view(desk: dict) -> None:
    root = desk["root"]
    view = task_view(root, desk["execution"])
    task = view["task"]
    assert task["goal"] == "goal of View golden execution" and task["on_board"] is True
    assert task["pills"][0]["how_not"] == "how not text" and task["atoms"][0]["answer"] == "the answer"
    assert view["next"]["next_actions"] and view["next"]["advance_when"]
    assert view["revision"] == run_view(root, "task", {"id": desk["execution"]})["revision"]
    assert main(["edit", "task", desk["execution"], "goal", "a new goal", "--root", str(root)]) == 0
    moved = task_view(root, desk["execution"])
    assert moved["task"]["goal"] == "a new goal" and moved["revision"] != view["revision"]


def test_unknown_task_raises(desk: dict) -> None:
    with pytest.raises(ViewError):
        task_view(desk["root"], "task-nope")


def test_a_desk_without_board_is_a_view_error(tmp_path: Path) -> None:
    with pytest.raises(ViewError, match="No desk board"):
        board_view(tmp_path)


def test_drawer_inbox_and_agents_read_what_is_on_disk(desk: dict, capsys: pytest.CaptureFixture[str]) -> None:
    root = desk["root"]
    runs = root / "runs/subagents/index.jsonl"
    runs.parent.mkdir(parents=True)
    runs.write_text(
        json.dumps({"task_id": desk["execution"], "run_id": None, "run_dir": None, "mode": "manual", "commit": None})
        + "\n"
        + json.dumps({"task_id": "task-gone", "run_id": "r1", "run_dir": "runs/subagents/x", "commit": None})
        + "\n",
        encoding="utf-8",
    )
    drawer = drawer_view(root)
    [entry] = drawer["tasks"]
    assert entry["title"] == "Deferred idea" and entry["status"] == "deferred"
    assert entry["markdown"] == (root / entry["path"]).read_text(encoding="utf-8")
    assert entry["command"].startswith(f"deskops add task --root . --from-drawer {entry['path']} --title ")

    inbox = inbox_view(root)
    listed = _cli_json(capsys, "message", "list", "--root", str(root), "--format", "json")["notes"]
    assert [note["id"] for note in inbox["notes"]] == [note["id"] for note in listed]
    [note] = inbox["notes"]
    assert (
        note["title"] == "Open question" and note["body"] == "Question body" and note["date"] == "2026-11-04T10:16:00"
    )
    assert note["revision"] == hashlib.sha256((root / note["path"]).read_bytes()).hexdigest()

    agents = agents_view(
        root, workers_provider=lambda: [{"pane_id": "w1:p1", "agent": "pi", "agent_status": "idle", "cwd": str(root)}]
    )
    assert agents["live_workers"] == 1 and agents["workers"][0]["pane"] == "w1:p1"
    assert [run["task_id"] for run in agents["runs"]] == ["task-gone", desk["execution"]]
    assert [run["on_board"] for run in agents["runs"]] == [False, True]


def test_a_new_note_and_a_new_drawer_item_show_in_their_views_without_desk_update(desk: dict) -> None:
    """The writes track what they write (message send, promote), so the store-listed views see
    them at once; the drawer candidate is tracked as ``drawer-<stem>``, apart from any task."""
    root = desk["root"]
    assert (
        main(["message", "send", "--root", str(root), "--title", "Fresh note", "--kind", "unclear", "Fresh body"]) == 0
    )
    assert "Fresh note" in [note["title"] for note in inbox_view(root)["notes"]]
    fresh = next((root / "desk" / "inbox").glob("*-fresh-note.md"))
    assert main(["promote", "inbox-to-drawer-task", fresh.stem, "--root", str(root)]) == 0
    assert "Fresh note" not in [note["title"] for note in inbox_view(root)["notes"]]
    [entry] = [entry for entry in drawer_view(root)["tasks"] if entry["title"] == "Fresh note"]
    assert (
        api.select_documents(root / ".sldb", {"path_glob": entry["path"]})[0]["name"]
        == "drawer-" + Path(entry["path"]).stem
    )
    # The glob covers it: store.yaml does not grow a path per candidate.
    assert entry["path"] not in (root / ".sldb" / "store.yaml").read_text(encoding="utf-8")


def test_an_alert_note_is_sent_and_shows_as_an_alert_in_the_inbox_view(
    desk: dict, capsys: pytest.CaptureFixture[str]
) -> None:
    """D5: `message send --kind alert` creates a valid note that the inbox view marks as an alert."""
    root = desk["root"]
    assert (
        main(["message", "send", "--root", str(root), "--title", "Disk almost full", "--kind", "alert", "Alert body"])
        == 0
    )
    capsys.readouterr()
    inbox = inbox_view(root)
    assert inbox["errors"] == []
    [note] = [item for item in inbox["notes"] if item["title"] == "Disk almost full"]
    assert note["kind"] == "alert"
    assert "kind: alert" in (root / note["path"]).read_text(encoding="utf-8")
    assert main(["view", "inbox", "--root", str(root)]) == 0
    line = next(item for item in capsys.readouterr().out.splitlines() if "Disk almost full" in item)
    assert "alert" in line


def test_desk_update_writes_the_drawer_glob_on_a_desk_that_tracked_its_candidates_by_path(
    desk: dict, capsys: pytest.CaptureFixture[str]
) -> None:
    from sldb.api import DeclaredStore

    root = desk["root"]
    store = DeclaredStore.at(root / ".sldb")
    current = store.load_declaration()
    store.save_declaration(
        current.model_copy(update={"include": [rule for rule in current.include if not rule.get("name_prefix")]})
    )
    assert main(["desk", "update", "--root", str(root)]) == 1
    assert "lacks the package's renaming globs" in capsys.readouterr().out
    assert main(["desk", "update", "--apply", "--root", str(root)]) == 0
    assert any(rule.get("name_prefix") == "drawer-" for rule in store.load_declaration().include)
    capsys.readouterr()
    assert main(["desk", "update", "--root", str(root)]) == 0


def test_agents_without_herdr_reports_the_cause(desk: dict) -> None:
    def broken() -> list:
        raise RuntimeError("herdr not running")

    agents = agents_view(desk["root"], workers_provider=broken)
    assert agents["workers"] is None and "herdr not running" in agents["workers_error"]
    assert agents["errors"][0]["reference"] == "runtime workers"


def test_no_view_writes(desk: dict) -> None:
    root = desk["root"]
    board_view(root)  # the first read may build the store's caches
    before = _tree_hash(root)
    board_view(root)
    task_view(root, desk["execution"])
    drawer_view(root)
    inbox_view(root)
    agents_view(root, workers_provider=lambda: [])
    assert _tree_hash(root) == before


def test_view_text_lists_the_board(desk: dict, capsys: pytest.CaptureFixture[str]) -> None:
    capsys.readouterr()
    assert main(["view", "board", "--root", str(desk["root"])]) == 0
    assert desk["execution"] in capsys.readouterr().out


def test_a_store_without_the_viewdocs_is_an_error_envelope(
    lifecycle_desk: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """A store where sldb finds no ViewDoc `board` (neither its own nor a linked one) is sldb's
    error in the envelope, not an invented view. Since sldb resolves a ViewDoc of a linked store
    (H9, sldb 04a0e94e), whether a test desk finds the package's views depends on whether the
    deskops repo's own store was built (CI builds it first), so the missing view is simulated at
    sldb's API instead of relied on."""
    from sldb.core.exceptions import SLDBDocumentTargetError

    def no_view(store, name, params=None):
        raise SLDBDocumentTargetError(f"Unknown view: {name}")

    monkeypatch.setattr(api, "run_view", no_view)
    capsys.readouterr()
    assert main(["view", "board", "--root", str(lifecycle_desk), "--format", "json"]) == 1
    error = json.loads(capsys.readouterr().out)["error"]
    assert error["message"] == "Unknown view: board"


def test_view_is_registered_read_only() -> None:
    from deskops.surfaces.cli.registry import command_registry

    view_commands = [command for command in command_registry() if command.path[0] == "view"]
    assert {command.path for command in view_commands} == {
        ("view",),
        ("view", "board"),
        ("view", "task"),
        ("view", "drawer"),
        ("view", "inbox"),
        ("view", "agents"),
    }
    assert not any(command.mutates for command in view_commands)


def test_the_old_view_service_is_gone() -> None:
    hits = [
        f"{path.relative_to(REPO)}"
        for path in (REPO / "deskops").rglob("*.py")
        if "desk_view" in path.read_text(encoding="utf-8") or "DeskView" in path.read_text(encoding="utf-8")
    ]
    assert hits == []


def test_a_gate_read_failure_is_the_card_error(desk: dict, monkeypatch: pytest.MonkeyPatch) -> None:
    """`_gates` turns a failure to read the transitions into the card's error, not a crash."""
    from deskops.core import lifecycle

    def no_graph(*args: object, **kwargs: object) -> list:
        raise RuntimeError("lifecycle graph unavailable")

    monkeypatch.setattr(lifecycle, "transitions_from", no_graph)
    view = board_view(desk["root"])
    errors = [item for item in view["errors"] if item["cause"].startswith("Lifecycle gates unavailable: ")]
    assert errors and errors[0]["cause"] == "Lifecycle gates unavailable: lifecycle graph unavailable"


def test_a_closeout_read_failure_is_the_card_error(desk: dict, monkeypatch: pytest.MonkeyPatch) -> None:
    """`_closeout` records a failed read-only verify instead of dropping the task view; the board does not run it."""

    def broken(self: DeskopsOperations, task_selector: str, **kwargs: object) -> dict:
        raise RuntimeError("closeout unavailable")

    monkeypatch.setattr(DeskopsOperations, "verify_task_closeout", broken)
    view = task_view(desk["root"], desk["closeout"])
    assert any(item["cause"] == "verify_task_closeout failed: closeout unavailable" for item in view["errors"])
    assert view["task"]["closeout"] is None
    assert all(
        card["closeout"] is not None for column in board_view(desk["root"])["columns"] for card in column["tasks"]
    )


def test_task_receipts_are_the_reviewdocs_of_the_task_with_their_anchor_state(
    desk: dict, capsys: pytest.CaptureFixture[str]
) -> None:
    """`task.receipts`: one entry per ReviewDoc whose subject is the task (graph_ui note
    20261116-095054), with the anchor_state sldb derives for `^subject`; a task without
    receipts gets an empty list and another task's receipts are not its own."""
    import yaml

    root = desk["root"]
    assert task_view(root, desk["execution"])["task"]["receipts"] == []
    evidence = root / "notes" / "repro.txt"
    evidence.parent.mkdir(parents=True, exist_ok=True)
    evidence.write_text("reproduced\n", encoding="utf-8")
    for _ in range(2):
        assert (
            main(
                [
                    "review",
                    "record",
                    desk["execution"],
                    "--kind",
                    "reproduction",
                    "--evidence",
                    "notes/repro.txt",
                    "--reason",
                    "x",
                    "--root",
                    str(root),
                ]
            )
            == 0
        )
    capsys.readouterr()

    receipts = _cli_json(capsys, "view", "task", desk["execution"], "--root", str(root), "--format", "json")["task"][
        "receipts"
    ]
    assert len(receipts) == 2
    assert all(set(item) == {"id", "kind", "verdict", "anchor_state", "created_at"} for item in receipts)
    assert [(item["kind"], item["verdict"], item["anchor_state"]) for item in receipts] == [
        ("reproduction", "pending", "intact")
    ] * 2
    assert receipts == sorted(receipts, key=lambda item: (item["created_at"], item["id"]))
    other = task_view(root, desk["testing"])["task"]["receipts"]  # the fixture's activation receipts
    assert other and not {item["id"] for item in other} & {item["id"] for item in receipts}

    capsys.readouterr()
    assert main(["view", "task", desk["execution"], "--root", str(root), "--format", "yaml"]) == 0
    assert yaml.safe_load(capsys.readouterr().out)["task"]["receipts"] == receipts
    assert main(["view", "task", desk["execution"], "--root", str(root)]) == 0
    text = capsys.readouterr().out.splitlines()
    assert [line for line in text if line.startswith("receipt ")] == [
        f"receipt {r['id']} {r['kind']} {r['verdict']} {r['anchor_state']} {r['created_at']}" for r in receipts
    ]

    # The anchor follows the task's contract: a changed goal leaves the receipts `changed`.
    assert main(["edit", "task", desk["execution"], "goal", "a new goal", "--root", str(root)]) == 0
    moved = task_view(root, desk["execution"])["task"]["receipts"]
    assert [item["id"] for item in moved] == [item["id"] for item in receipts]
    assert {item["anchor_state"] for item in moved} == {"changed"}


def test_a_card_shows_the_pills_and_atoms_its_task_inherits_as_sldb_composes_them(
    desk: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    """H6 as data: TaskDoc's `__inherits__` makes sldb compose `pills__effective` and
    `atoms__effective`; the board card of a child shows its parent's pill and atom without
    deskops reading any task, and its gates match `show_task` as for every card."""
    from deskops.operations import DeskopsOperations
    from tests.view_desk import _task

    child = _task(desk["ops"], "View golden child", inherits_from=[desk["execution"]])

    def no_task_reads(*args: object, **kwargs: object) -> None:
        raise AssertionError("the board read a task in Python")

    with monkeypatch.context() as patched:
        patched.setattr(DeskopsOperations, "task_record", no_task_reads)
        patched.setattr(DeskopsOperations, "show_task", no_task_reads)
        view = board_view(desk["root"])
    assert not any("read a task" in e["cause"] for e in view["errors"])
    cards = {card["id"]: card for column in view["columns"] for card in column["tasks"]}
    assert [p["id"] for p in cards[child]["pills"]] == [desk["pill"]]
    assert [a["id"] for a in cards[child]["atoms"]] == [desk["atom"]]
    _, gates = desk["ops"].show_task(child)
    assert cards[child]["gates"] == gates


def test_card_tags_owner_and_host_in_board_and_task(desk: dict, capsys: pytest.CaptureFixture[str]) -> None:
    """`CARD.tags` are the effective tags (inherited included, the ones `--tag` matches),
    `CARD.owner`/`CARD.host` their first `owner:`/`host:` value or null; the board reads
    them from `tags__effective` without reading tasks in Python (see the pills/atoms test)."""
    from tests.view_desk import _task

    tagged = _task(desk["ops"], "Tagged card", tags=["owner:jp", "host:local"])
    child = _task(desk["ops"], "Tagged child", inherits_from=[tagged])
    expected_tags = ["owner:jp", "host:local"]

    board = _cli_json(capsys, "view", "board", "--root", str(desk["root"]), "--format", "json")
    cards = {card["id"]: card for column in board["columns"] for card in column["tasks"]}
    for task_id in (tagged, child):
        assert cards[task_id]["tags"] == expected_tags
        assert cards[task_id]["owner"] == "jp" and cards[task_id]["host"] == "local"
    untagged = cards[desk["execution"]]
    assert untagged["tags"] == [] and untagged["owner"] is None and untagged["host"] is None

    for task_id in (tagged, child):
        task = _cli_json(capsys, "view", "task", task_id, "--root", str(desk["root"]), "--format", "json")["task"]
        assert task["tags"] == expected_tags and task["owner"] == "jp" and task["host"] == "local"
    task = task_view(desk["root"], desk["execution"])["task"]
    assert task["tags"] == [] and task["owner"] is None and task["host"] is None

    assert main(["view", "board", "--root", str(desk["root"])]) == 0
    assert "owner:jp host:local" in capsys.readouterr().out
    assert main(["view", "task", tagged, "--root", str(desk["root"])]) == 0
    assert "owner jp host local" in capsys.readouterr().out
