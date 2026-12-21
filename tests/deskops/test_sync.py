"""deskops sync: it reports what is not integrated on every machine, and changes nothing."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from deskops import sync_probe
from deskops.operations import interface, sincronia
from deskops.operations.interface import OperationError

SLUG = "acme/uno"


def _git(root: Path, *argv: str) -> str:
    done = subprocess.run(["git", "-C", str(root), *argv], check=True, capture_output=True, text=True)
    return done.stdout.strip()


def _commit(root: Path, name: str, message: str = "cambio") -> str:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(message, encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", message)
    return _git(root, "rev-parse", "HEAD")


class Mundo:
    """One repo with a published ``main``, the desk that runs sync, and what GitHub answers."""

    def __init__(self, tmp: Path) -> None:
        self.repo = tmp / "repos" / "uno"
        self.repo.mkdir(parents=True)
        _git(self.repo, "init", "-q", "-b", "main")
        _git(self.repo, "config", "user.email", "t@example.invalid")
        _git(self.repo, "config", "user.name", "t")
        _git(self.repo, "remote", "add", "origin", f"git@github.com:{SLUG}.git")
        self.publish(_commit(self.repo, "a.txt"))
        self.pulls: list[dict[str, Any]] = []
        self.failing: tuple[str, ...] = ()
        self.desk = tmp / "coordinador"
        (self.desk / "desk").mkdir(parents=True)
        self.configure()

    def publish(self, sha: str) -> None:
        _git(self.repo, "update-ref", "refs/remotes/origin/main", sha)
        self.tips = {"main": sha}

    def configure(self, **extra: Any) -> None:
        settings = {"roots": [str(self.repo.parent)], "accounts": {"acme": {}}, **extra}
        (self.desk / "desk" / "config.json").write_text(json.dumps({"sync": settings}), encoding="utf-8")

    def run(self, argv: list[str], **kwargs: Any) -> str:
        """GitHub and SSH are played here; the local probe runs for real."""
        if argv[0] in self.failing:
            raise OperationError(f"{argv[0]}: caído")
        if argv[:2] == ["gh", "api"]:
            return "\n".join(f"{name} {sha}" for name, sha in self.tips.items())
        if argv[0] == "gh":
            return json.dumps(self.pulls)
        if argv[0] == "ssh":
            argv = [sys.executable, "-I", "-", json.dumps({"roots": [str(self.repo.parent)]})]
        return subprocess.run(argv, input=kwargs["stdin"], capture_output=True, text=True, check=True).stdout

    def sync(self, **kwargs: Any) -> list[dict[str, Any]]:
        return interface.sync(root=str(self.desk), **kwargs)

    def only(self) -> tuple[str, str]:
        rows = [row for row in self.sync() if row["host"] == "local"]
        assert len(rows) == 1
        return rows[0]["estado"], " | ".join(rows[0]["causas"])


@pytest.fixture()
def mundo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Mundo:
    world = Mundo(tmp_path)
    monkeypatch.setattr(sincronia, "_run", world.run)
    return world


def test_clean_published_repo_is_up_to_date(mundo: Mundo) -> None:
    assert mundo.only() == ("al_dia", "")


def test_commit_that_exists_only_here(mundo: Mundo) -> None:
    _commit(mundo.repo, "b.txt")
    state, causes = mundo.only()
    assert state == "requiere_decision"
    assert "main: 1 commits solo aquí" in causes


def test_checkout_behind_github_can_be_applied(mundo: Mundo) -> None:
    mundo.tips = {"main": "f" * 40}
    assert mundo.only() == ("aplicable", "main distinto a GitHub: avanzar")


def test_checkout_behind_with_changes_needs_a_decision(mundo: Mundo) -> None:
    mundo.tips = {"main": "f" * 40}
    (mundo.repo / "a.txt").write_text("otro", encoding="utf-8")
    assert mundo.only()[0] == "requiere_decision"


def test_dirty_files_say_how_many_are_of_the_desk(mundo: Mundo) -> None:
    _commit(mundo.repo, "desk/nota.md")
    mundo.publish(_git(mundo.repo, "rev-parse", "HEAD"))
    (mundo.repo / "desk" / "nota.md").write_text("x", encoding="utf-8")
    (mundo.repo / "a.txt").write_text("x", encoding="utf-8")
    assert "checkout principal: 2 sin commitear (1 en desk/)" in mundo.only()[1]


def _worktree(mundo: Mundo) -> tuple[Path, str]:
    path = mundo.repo.parent.parent / "wt"
    _git(mundo.repo, "worktree", "add", "-q", "-b", "feat", str(path))
    return path, _commit(path, "feat.txt")


def test_squash_merged_worktree_is_closable_by_its_pull_request_head(mundo: Mundo) -> None:
    _, head = _worktree(mundo)
    mundo.pulls = [{"number": 7, "state": "MERGED", "headRefOid": head}]
    assert mundo.only() == ("aplicable", "worktree wt: PR #7 integrado, cerrar")


def test_commit_after_the_merged_pull_request_is_not_closable(mundo: Mundo) -> None:
    path, head = _worktree(mundo)
    mundo.pulls = [{"number": 7, "state": "MERGED", "headRefOid": head}]
    _commit(path, "despues.txt")
    state, causes = mundo.only()
    assert state == "requiere_decision"
    assert "worktree wt: 2 commits solo aquí" in causes


def test_dirty_merged_worktree_is_not_closable(mundo: Mundo) -> None:
    path, head = _worktree(mundo)
    mundo.pulls = [{"number": 7, "state": "MERGED", "headRefOid": head}]
    (path / "suelto.txt").write_text("x", encoding="utf-8")
    assert mundo.only()[0] == "requiere_decision"


def test_branch_without_worktree_and_stash(mundo: Mundo) -> None:
    _git(mundo.repo, "checkout", "-q", "-b", "suelta")
    _commit(mundo.repo, "s.txt")
    _git(mundo.repo, "checkout", "-q", "main")
    (mundo.repo / "a.txt").write_text("x", encoding="utf-8")
    _git(mundo.repo, "stash")
    causes = mundo.only()[1]
    assert "rama suelta" in causes and "1 commits solo aquí" in causes
    assert "1 stashes" in causes


def test_integrated_open_task_and_inbox(mundo: Mundo) -> None:
    for name in ("tasks/task-hecha.md", "tasks/task-otra.md", "tasks/Board.md", "inbox/nota.md"):
        _commit(mundo.repo, f"desk/{name}")
    mundo.publish(_commit(mundo.repo, "c.txt", "feat: algo\n\nTask-Id: task-hecha"))
    causes = mundo.only()[1]
    assert "desk: tareas integradas sin cerrar: task-hecha" in causes
    assert "task-otra" not in causes
    assert "desk: 1 notas en el inbox" in causes


def test_desk_of_an_old_checkout_is_not_judged(mundo: Mundo) -> None:
    mundo.publish(_commit(mundo.repo, "desk/inbox/nota.md"))
    mundo.tips = {"main": "f" * 40}
    assert mundo.only() == ("aplicable", "main distinto a GitHub: avanzar")


def test_repo_without_commits(mundo: Mundo) -> None:
    vacio = mundo.repo.parent / "vacio"
    (vacio / "desk").mkdir(parents=True)
    (vacio / "desk" / "nota.md").write_text("x", encoding="utf-8")
    _git(vacio, "init", "-q")
    causes = [" | ".join(row["causas"]) for row in mundo.sync() if row["repo"] == "vacio"]
    assert "repo sin ningún commit, 1 archivos" in causes[0]


@pytest.mark.parametrize("common", ["/r/.git/modules/shared/x", "/r/.git/worktrees/wt/modules/shared/x"])
def test_submodules_belong_to_their_superproject(common: str) -> None:
    assert sync_probe.SUBMODULE.search(common)
    assert not sync_probe.SUBMODULE.search("/r/modules/x/.git")


def test_repo_without_remote_is_reported_when_it_has_a_desk(mundo: Mundo) -> None:
    _git(mundo.repo, "remote", "remove", "origin")
    assert mundo.sync() == []
    _commit(mundo.repo, "desk/nota.md")
    assert "sin remoto en GitHub" in mundo.only()[1]


def test_github_down_is_never_up_to_date(mundo: Mundo) -> None:
    mundo.failing = ("gh",)
    state, causes = mundo.only()
    assert state == "no_revisado"
    assert "GitHub no respondió" in causes


def test_machine_down_is_reported_and_the_others_still_answer(mundo: Mundo) -> None:
    mundo.configure(hosts=[{"name": "torre", "ssh": "torre", "roots": ["/srv"]}])
    assert {row["host"]: row["estado"] for row in mundo.sync()} == {"local": "al_dia", "torre": "al_dia"}
    mundo.failing = ("ssh",)
    assert {row["host"]: row["estado"] for row in mundo.sync()} == {"local": "al_dia", "torre": "no_revisado"}


def test_missing_folder_is_not_silent(mundo: Mundo) -> None:
    mundo.configure(roots=[str(mundo.repo.parent), "/no/existe"])
    assert ["no existe la carpeta /no/existe"] in [row["causas"] for row in mundo.sync()]


def test_identity_and_alias_of_the_organization(mundo: Mundo) -> None:
    mundo.configure(accounts={"acme": {"email": "otro@example.invalid", "ssh_alias": "github-acme"}})
    causes = mundo.only()[1]
    assert "commitea como t@example.invalid, no como otro@example.invalid" in causes
    assert "no usa el alias github-acme" in causes


def test_open_pull_requests_have_one_row_and_org_filters(mundo: Mundo) -> None:
    mundo.pulls = [{"number": 3, "state": "OPEN", "headRefOid": "e" * 40}]
    assert [row["causas"] for row in mundo.sync() if row["host"] == "github"] == [["1 PRs abiertos: #3"]]
    assert mundo.sync(org="otra") == []


def test_unknown_machine_and_missing_configuration_are_refused(mundo: Mundo) -> None:
    with pytest.raises(OperationError, match="no está en sync.hosts"):
        mundo.sync(host="nadie")
    (mundo.desk / "desk" / "config.json").write_text("{}", encoding="utf-8")
    with pytest.raises(OperationError, match="falta sync.roots"):
        mundo.sync()


def _snapshot(repo: Path) -> tuple[str, str, bytes]:
    return _git(repo, "for-each-ref"), _git(repo, "status", "--porcelain"), (repo / ".git" / "index").read_bytes()


def test_sync_changes_nothing(mundo: Mundo) -> None:
    (mundo.repo / "a.txt").write_text("otro", encoding="utf-8")
    before = _snapshot(mundo.repo)
    mundo.sync()
    assert _snapshot(mundo.repo) == before


def test_probe_needs_only_the_standard_library(mundo: Mundo) -> None:
    source = Path(sync_probe.__file__).read_text(encoding="utf-8")
    done = subprocess.run(
        [sys.executable, "-I", "-S", "-", json.dumps({"roots": [str(mundo.repo.parent)]})],
        input=source,
        capture_output=True,
        text=True,
        check=True,
    )
    assert [repo["path"] for repo in json.loads(done.stdout)["repos"]] == [str(mundo.repo)]


@pytest.mark.parametrize(
    ("remote", "slug"),
    [
        ("https://github.com/acme/uno.git", "acme/uno"),
        ("git@github-antonia:acme/uno.git", "acme/uno"),
        ("ssh://git@github.com/acme/uno", "acme/uno"),
        ("https://gitlab.com/acme/uno.git", ""),
        ("/srv/repos/uno", ""),
    ],
)
def test_slug(remote: str, slug: str) -> None:
    assert sincronia._slug(remote) == slug
