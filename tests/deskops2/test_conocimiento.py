"""deskops2 knowledge and communication (R5): atoms, drawer, issues, messages, registry.

In-process CLI runs (``build_app``) against throwaway desks: each family once,
through the generated command names. Setup documents go through ``deskops2.create``
(the same call ``add`` will use); no test imports the old package.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from deskops2 import create
from deskops2.operations import interface
from deskops2.surfaces.cli import build_app


@pytest.fixture(autouse=True)
def _home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    home = tmp_path / "home"
    home.mkdir(exist_ok=True)
    monkeypatch.setenv("HOME", str(home))
    return home


@pytest.fixture()
def desk(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "proj"
    root.mkdir()
    monkeypatch.chdir(root)
    return root


def _ok(*argv: str) -> None:
    with pytest.raises(SystemExit) as done:
        build_app()(list(argv))
    assert done.value.code == 0


def _run(capsys: pytest.CaptureFixture[str], *argv: str) -> str:
    _ok(*argv)
    return capsys.readouterr().out


def _fail(*argv: str) -> tuple[int, str]:
    with pytest.raises(SystemExit) as done:
        build_app()(list(argv))
    return done.value.code, ""


def _atom(title: str, answer: str = "Answer.", **extra) -> str:
    atom_id = f"atom-{title.lower().replace(' ', '-')}"
    create(
        ".",
        "AtomDoc",
        {"id": atom_id, "title": title, "five_wh_one_plus": "what", "answer": answer, **extra},
    )
    return atom_id


def test_interface_declares_the_r5_operations() -> None:
    for name in (
        "atoms_create", "atoms_split", "atoms_merge", "atoms_delete", "atoms_validate", "atoms_citations",
        "atoms_proto", "atoms_crossroad", "atoms_tree", "atoms_type", "atoms_add_namespace", "drawer_remove",
        "issue_list", "issue_close", "message_send", "message_list", "message_read", "message_ack",
        "message_wake", "repo_register", "repo_remove", "repo_whoami", "owner",
    ):
        assert name in interface.__all__


def test_cli_groups_by_r5_nouns(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit):
        build_app()(["--help"])
    out = capsys.readouterr().out
    for group in ("atoms", "drawer", "issue", "message", "repo", "owner"):
        assert group in out


def test_atoms_merge_validate_and_delete(desk: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _ok("init", ".")
    capsys.readouterr()
    source = _atom("Source one")
    target = _atom("Target one")
    (desk / "desk" / "tasks" / "task-ref.md").write_text(f"# Ref\n\nUses atom:{source}.\n", encoding="utf-8")

    out = _run(capsys, "atoms", "validate", source)
    assert "valid" in out

    out = _run(capsys, "atoms", "merge", source, "--into", target)
    assert f"Merged atom {source} into {target}" in out
    assert "Inbound references rewritten: 1" in out
    assert f"atom:{target}" in (desk / "desk" / "tasks" / "task-ref.md").read_text(encoding="utf-8")

    code, _ = _fail("atoms", "delete", target)
    assert code == 1  # the redirect stub still names it
    out = _run(capsys, "atoms", "delete", target, "--force")
    assert f"Deleted atom {target}" in out
    assert not (desk / "desk" / "atoms" / f"{target}.md").exists()


def test_atoms_validate_all_reports_errors(desk: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _ok("init", ".")
    capsys.readouterr()
    (desk / "desk" / "atoms" / "atom-bad.md").write_text(
        "---\nid: bad-atom\ntitle: Bad\nfive_wh_one_plus: what\nprovenance: docs/missing.md\n---\n\n"
        "# Bad\n\n## Answer\n\nBroken.\n",
        encoding="utf-8",
    )
    with pytest.raises(SystemExit) as done:
        build_app()(["atoms", "validate", "--all"])
    assert done.value.code == 1
    err = capsys.readouterr().err
    assert "Atom: bad-atom" in err
    assert "atom id must follow slug convention atom-<slug>" in err
    assert "provenance is not resolvable: docs/missing.md" in err


def test_atoms_create_split_and_citations(desk: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _ok("init", ".")
    capsys.readouterr()
    import subprocess

    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=desk, check=True)
    subprocess.run(["git", "add", "-A"], cwd=desk, check=True)
    (desk / "docs").mkdir()
    (desk / "docs" / "source.mmd").write_text("flowchart TB\n  A --> B\n", encoding="utf-8")
    out = _run(
        capsys, "atoms", "create", "atom-from-diagram", "--five-wh-one-plus", "what",
        "--from-diagram", "docs/source.mmd",
    )
    assert "Created atom atom-from-diagram" in out
    assert "Source kind: diagram" in out

    out = _run(
        capsys, "atoms", "split", "atom-from-diagram", "--into", "atom-part", "--answer", "A --> B",
    )
    assert "Split atom atom-from-diagram into atom-part" in out

    out = _run(capsys, "atoms", "citations")
    assert "Citations:" in out


def test_atoms_domain_tree_and_namespace(desk: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _ok("init", ".")
    capsys.readouterr()
    _run(capsys, "atoms", "crossroad", "shop", "--title", "Shop", "--content", "The shop.")
    _run(capsys, "atoms", "crossroad", "shop.cart", "--title", "Cart", "--content", "Carts.")
    _run(capsys, "atoms", "proto", "proto-cart", "--title", "Cart", "--tag", "domain:shop.cart")
    out = _run(capsys, "atoms", "tree", "--format", "json")
    assert json.loads(out)["roots"][0]["children"][0]["items"][0]["id"] == "proto-cart"
    out = _run(
        capsys, "atoms", "type", "proto-cart", "--model", "AtomDoc", "--content-field", "answer",
        "--data", '{"five_wh_one_plus": "what"}',
    )
    assert "Typed protoatom proto-cart as AtomDoc atom-cart" in out
    out = _run(
        capsys, "atoms", "add-namespace", "ruta-critica", "--meaning", "Prioridad",
        "--use-when", "Bloquea el hito", "--do-not-use-when", "General",
    )
    assert "Added atom tag namespace ruta-critica" in out
    assert "ruta-critica" in (desk / ".sldb" / "store.yaml").read_text(encoding="utf-8")


def test_drawer_remove_and_issues(desk: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _ok("init", ".")
    capsys.readouterr()
    (desk / "desk" / "drawer" / "tasks").mkdir(parents=True)
    (desk / "desk" / "drawer" / "tasks" / "task-old.md").write_text("# Old\n", encoding="utf-8")
    out = _run(capsys, "drawer", "remove", "task-old")
    assert "Removed drawer entry desk/drawer/tasks/task-old.md" in out

    (desk / "desk" / "drawer" / "issues").mkdir(parents=True)
    (desk / "desk" / "drawer" / "issues" / "issue-demo.md").write_text(
        "# Demo\n\n## Status\n\nopen\n", encoding="utf-8"
    )
    out = _run(capsys, "issue", "list")
    assert "issue-demo | open | Demo" in out
    out = _run(capsys, "issue", "close", "issue-demo", "--reason", "Done")
    assert "Closed issue issue-demo" in out
    assert "## Resolution" in (desk / "desk" / "drawer" / "issues" / "issue-demo.md").read_text(encoding="utf-8")


def test_messages_send_list_read_ack(desk: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _ok("init", ".")
    capsys.readouterr()
    out = _run(capsys, "message", "send", "Body here.", "--title", "Hello", "--format", "json")
    sent = json.loads(out)
    assert sent["verified"] is True
    note = Path(sent["path"]).stem

    out = _run(capsys, "message", "list")
    assert note in out and "Hello" in out
    out = _run(capsys, "message", "read", note)
    assert "Body here." in out
    out = _run(capsys, "message", "ack", note, "--reason", "seen", "--format", "json")
    assert json.loads(out)["status"] == "closed"
    text = (desk / "desk" / "inbox" / f"{note}.md").read_text(encoding="utf-8")
    assert "status: closed" in text and "ack_reason: seen" in text

    out = _run(capsys, "message", "wake")
    assert "sin identity" in out


def test_registry_and_owner(desk: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _ok("init", ".")
    capsys.readouterr()
    out = _run(capsys, "repo", "register", "Proj", ".", "--owns-topics", "cocina")
    assert "Tracked 'repo-proj'" in out
    out = _run(capsys, "repo", "whoami")
    assert out.strip() == "proj"
    out = _run(capsys, "owner", "cocina")
    assert out.strip() == "proj"
    out = _run(capsys, "repo", "remove", "proj")
    assert "repo-proj.md" in out
