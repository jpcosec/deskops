"""`deskops doctor` finds absolute paths in the desk; `--repair` writes them as addresses any machine resolves.

The fixtures live under tmp_path: ``<tmp>/eco/`` is the ecosystem folder, ``eco/project`` the desk
under test and ``eco/sldb``, ``eco/spec2viz`` its neighbours, linked in ``.sldb/store.yaml``.
Paths of "another machine" are ``/home/jp/proyectos/eco/<repo>``, whose ecosystem folder is
named like the fixture's.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from deskops.core.doc_access import read_doc
from deskops.core.identity import load_repository_registry
from deskops.core.models import RepositoryDoc, TaskDoc
from deskops.ops import absolute_paths
from deskops.surfaces.cli.main import main

OTHER = "/home/jp/proyectos/eco"


def _out(capsys) -> str:
    return capsys.readouterr().out


def _eco(tmp_path: Path, capsys, *, neighbours=("sldb", "spec2viz")) -> Path:
    eco = tmp_path / "eco"
    root = eco / "project"
    root.mkdir(parents=True)
    for name in neighbours:
        # A neighbour is a repository with a store: a bare `.sldb/` directory is
        # "not-a-store" for sldb's link check (store/link-broken is an error).
        store_dir = eco / name / ".sldb"
        store_dir.mkdir(parents=True)
        (store_dir / "store.yaml").write_text("version: 1\nlinks: []\nmodels: []\n", encoding="utf-8")
    assert main(["init", str(root)]) == 0
    capsys.readouterr()
    store = root / ".sldb" / "store.yaml"
    text = store.read_text(encoding="utf-8")
    links = "".join(f"- name: {n}\n  path: ../{n}/.sldb\n" for n in neighbours)
    # `init` writes an empty `links: []`; older declarations wrote a bare `links:` line.
    if "links: []\n" in text:
        text = text.replace("links: []\n", "links:\n" + links, 1)
    else:
        assert "links:\n" in text
        text = text.replace("links:\n", "links:\n" + links, 1)
    store.write_text(text, encoding="utf-8")
    return root


def _register(root: Path, capsys, name: str, path: str) -> Path:
    assert main(["repo", "register", name, path, "--store", str(root / ".sldb")]) == 0
    capsys.readouterr()
    return root / "desk" / "registry" / f"repo-{name}.md"


def _set_path(doc: Path, value: str) -> None:
    lines = doc.read_text(encoding="utf-8").splitlines()
    doc.write_text(
        "\n".join(f"path: {value}" if ln.startswith("path:") else ln for ln in lines) + "\n", encoding="utf-8"
    )


def _task(root: Path, capsys, title: str, files: list[str], references: list[str] | None = None) -> Path:
    assert (
        main(
            [
                "add",
                "task",
                "--root",
                str(root),
                "--title",
                title,
                "--why",
                "w",
                "--goal",
                "g",
                "--scope",
                "s",
                "--implementation-path",
                "i",
                "--done-when",
                "d",
            ]
        )
        == 0
    )
    capsys.readouterr()
    (path,) = [p for p in (root / "desk" / "tasks").glob("task-*.md") if p.name.startswith("task-" + title.split()[0])]
    text = path.read_text(encoding="utf-8")

    def block(key, vals):
        return f"{key}:\n" + "".join(f"- {v}\n" for v in vals) if vals else f"{key}: []\n"

    text = text.replace("files: []\n", block("files", files), 1)
    text = text.replace("references: []\n", block("references", references or []), 1)
    path.write_text(text, encoding="utf-8")
    assert main(["desk", "update", "--apply", "--root", str(root)]) == 0  # the store indexes the hand-made fixture
    capsys.readouterr()
    return path


def _doctor(root: Path, capsys, *extra: str) -> tuple[int, str]:
    code = main(["doctor", "--root", str(root), *extra])
    return code, _out(capsys)


def _abs_lines(out: str) -> list[str]:
    return [ln for ln in out.splitlines() if "Absolute path:" in ln]


def test_a_path_that_exists_under_a_neighbour_becomes_a_relative_registry_path(tmp_path: Path, capsys) -> None:
    root = _eco(tmp_path, capsys)
    doc = _register(root, capsys, "sldb", "../sldb")
    _set_path(doc, str(tmp_path / "eco" / "sldb"))
    code, out = _doctor(root, capsys)
    assert code == 0 and "becomes ../sldb" in "\n".join(_abs_lines(out))
    code, out = _doctor(root, capsys, "--repair")
    assert code == 0 and "-> ../sldb" in out
    assert read_doc(doc, RepositoryDoc)["path"] == "../sldb"
    assert _abs_lines(_doctor(root, capsys)[1]) == []


def test_a_path_from_another_machine_is_placed_by_the_ecosystem_folder(tmp_path: Path, capsys) -> None:
    root = _eco(tmp_path, capsys)
    doc = _register(root, capsys, "spec2viz", "../spec2viz")
    _set_path(doc, f"{OTHER}/spec2viz")
    task = _task(root, capsys, "alpha", [f"{OTHER}/spec2viz/src/a.py"])
    _register(root, capsys, "sldb", "../sldb")
    code, out = _doctor(root, capsys, "--repair")
    assert code == 0, out
    assert read_doc(doc, RepositoryDoc)["path"] == "../spec2viz"
    assert read_doc(task, TaskDoc)["files"] == ["spec2viz:src/a.py"]
    assert _abs_lines(out) == []


def test_an_ambiguous_path_stays_an_alert_with_its_reason(tmp_path: Path, capsys) -> None:
    root = _eco(tmp_path, capsys)
    _register(root, capsys, "sldb", "../sldb")
    value = f"{OTHER}/sldb/x/eco/project/a.py"  # the folder appears twice: sldb, and the desk's own repo
    task = _task(root, capsys, "beta", [value])
    code, out = _doctor(root, capsys, "--repair")
    assert code == 0
    assert read_doc(task, TaskDoc)["files"] == [value]
    lines = _abs_lines(out)
    assert len(lines) == 1 and value in lines[0] and "not rewritten: ambiguous" in lines[0]
    assert "Desk is healthy, with" in out


def test_a_path_that_names_no_neighbour_is_left_with_its_reason(tmp_path: Path, capsys) -> None:
    root = _eco(tmp_path, capsys)
    task = _task(root, capsys, "gamma", ["/home/jp/AntonIA/repos/other/a.py", f"{OTHER}/unknown/a.py"])
    code, out = _doctor(root, capsys, "--repair")
    assert code == 0 and len(_abs_lines(out)) == 2
    assert "no '" in out and "names no repository" in out
    assert len(read_doc(task, TaskDoc)["files"]) == 2


def test_a_path_of_the_own_repo_is_relative_to_its_root_without_prefix(tmp_path: Path, capsys) -> None:
    root = _eco(tmp_path, capsys)
    task = _task(
        root,
        capsys,
        "delta",
        [str(root / "src" / "a.py"), f"{OTHER}/project/b.py"],
        references=[f"{OTHER}/project/docs/c.md"],
    )
    code, _out_ = _doctor(root, capsys, "--repair")
    assert code == 0
    payload = read_doc(task, TaskDoc)
    assert payload["files"] == ["src/a.py", "b.py"]
    assert payload["references"] == ["docs/c.md"]


def test_a_neighbour_without_registry_entry_is_an_alert(tmp_path: Path, capsys) -> None:
    root = _eco(tmp_path, capsys)
    task = _task(root, capsys, "eps", [f"{OTHER}/sldb/a.py"])
    code, out = _doctor(root, capsys, "--repair")
    assert code == 0 and "register it with deskops repo register" in out
    assert read_doc(task, TaskDoc)["files"] == [f"{OTHER}/sldb/a.py"]


def test_a_registry_with_two_repos_resolves_after_repair(tmp_path: Path, capsys) -> None:
    root = _eco(tmp_path, capsys)
    docs = {n: _register(root, capsys, n, f"../{n}") for n in ("sldb", "spec2viz")}
    _set_path(docs["sldb"], f"{OTHER}/sldb")
    _set_path(docs["spec2viz"], str(tmp_path / "eco" / "spec2viz"))
    task = _task(root, capsys, "zeta", [f"{OTHER}/sldb/a.py", str(tmp_path / "eco" / "spec2viz" / "b.py")])
    before = {e.id: e.repo_root for e in load_repository_registry(root / "desk", root)}
    assert before["sldb"] != (tmp_path / "eco" / "sldb").resolve()  # another machine: not there
    code, out = _doctor(root, capsys, "--repair")
    assert code == 0 and _abs_lines(out) == []
    after = {e.id: e.repo_root for e in load_repository_registry(root / "desk", root)}
    assert after == {
        "sldb": (tmp_path / "eco" / "sldb").resolve(),
        "spec2viz": (tmp_path / "eco" / "spec2viz").resolve(),
    }
    assert read_doc(task, TaskDoc)["files"] == ["sldb:a.py", "spec2viz:b.py"]


def test_the_exit_code_does_not_change_and_repair_is_idempotent(tmp_path: Path, capsys) -> None:
    root = _eco(tmp_path, capsys)
    doc = _register(root, capsys, "sldb", "../sldb")
    _set_path(doc, f"{OTHER}/sldb")
    assert _doctor(root, capsys)[0] == 0
    assert _doctor(root, capsys, "--repair")[0] == 0
    code, out = _doctor(root, capsys, "--repair")
    assert code == 0 and "Absolute path" not in out


@pytest.mark.parametrize(
    "value, absolute",
    [("/loop", False), ("//host/x", False), ("a/b", False), ("/home/jp/x/y", True), ("two words /a/b", False)],
)
def test_what_counts_as_an_absolute_path(value: str, absolute: bool) -> None:
    assert absolute_paths.looks_absolute(value) is absolute


def test_doctor_alerts_on_absolute_paths_and_credentials_in_the_versioned_config(tmp_path: Path, capsys) -> None:
    root = _eco(tmp_path, capsys)
    config = root / "desk" / "config.json"
    data = json.loads(config.read_text(encoding="utf-8"))
    data["sandbox"]["sandbox_root"] = "/mnt/ssd/proyectos/SLDB_1/sandbox"
    data["integrate"] = {
        "remote_url": "https://example.invalid/repo.git",
        "branch": "main",
        "suite": ["true"],
        "push_env": {
            "GIT_CONFIG_KEY_0": "credential.helper",
            "GIT_CONFIG_VALUE_0": "!f(){ echo password=secreto; }; f",
        },
    }
    config.write_text(json.dumps(data), encoding="utf-8")
    code, out = _doctor(root, capsys)
    assert code == 0, out
    assert "desk/config.json sandbox.sandbox_root: absolute path /mnt/ssd/proyectos/SLDB_1/sandbox" in out
    assert "desk/config.json integrate.push_env.GIT_CONFIG_KEY_0: credential.helper belongs" in out
    assert "secreto" not in out  # the credential value is never echoed
    # The same keys in the unversioned local file are where they belong: no alert.
    (root / "desk" / "config.local.json").write_text(
        json.dumps(
            {
                "sandbox": {"sandbox_root": "/mnt/ssd/proyectos/SLDB_1/sandbox"},
                "integrate": {"push_env": {"GIT_CONFIG_KEY_0": "credential.helper"}},
            }
        ),
        encoding="utf-8",
    )
    clean_versioned = json.loads(config.read_text(encoding="utf-8"))
    clean_versioned["sandbox"]["sandbox_root"] = ".tmp/deskops-sandbox"
    del clean_versioned["integrate"]["push_env"]
    config.write_text(json.dumps(clean_versioned), encoding="utf-8")
    code, out = _doctor(root, capsys)
    assert code == 0, out
    assert "desk/config.json sandbox.sandbox_root" not in out
    assert "credential.helper belongs" not in out


def test_build_neighbours_resolves_tilde_and_relative_entries_like_repository_root(
    tmp_path: Path, capsys, monkeypatch
) -> None:
    from deskops.core.doc_access import repository_root

    root = _eco(tmp_path, capsys)
    home = tmp_path / "home"
    (home / "tilde-repo").mkdir(parents=True)
    monkeypatch.setenv("HOME", str(home))
    tilde = _register(root, capsys, "tilde-repo", "../sldb")
    rel = _register(root, capsys, "rel-repo", "../spec2viz")
    _set_path(tilde, "~/tilde-repo")
    near = absolute_paths.build_neighbours(root)
    for doc, expected in ((tilde, home / "tilde-repo"), (rel, root.parent / "spec2viz")):
        repo = read_doc(doc, RepositoryDoc)
        assert repository_root(root, repo) == expected.resolve()
        assert expected.resolve() in near.ids
        assert repo["id"] in near.ids[expected.resolve()]
