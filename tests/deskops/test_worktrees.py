"""deskops worktrees finish: it merges and removes what is done, and never loses work."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from deskops import sync_probe
from deskops.operations import interface, sincronia, worktrees
from deskops.operations.interface import OperationError

SLUG = "acme/uno"
READY = {
    "state": "OPEN",
    "isDraft": False,
    "baseRefName": "main",
    "mergeStateStatus": "CLEAN",
    "statusCheckRollup": [{"conclusion": "SUCCESS"}],
}


def _git(root: Path, *argv: str) -> str:
    done = subprocess.run(["git", "-C", str(root), *argv], check=True, capture_output=True, text=True)
    return done.stdout.strip()


def _commit(root: Path, name: str) -> str:
    (root / name).write_text(name, encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", name)
    return _git(root, "rev-parse", "HEAD")


def _init(path: Path) -> Path:
    path.mkdir(parents=True)
    _git(path, "init", "-q", "-b", "main")
    _git(path, "config", "user.email", "t@example.invalid")
    _git(path, "config", "user.name", "t")
    return path


class Repo:
    """A repo with one worktree ``wt`` on branch ``feat``, and what GitHub answers about it."""

    def __init__(self, tmp: Path) -> None:
        self.root = _init(tmp / "uno")
        _git(self.root, "remote", "add", "origin", f"git@github.com:{SLUG}.git")
        (self.root / ".gitignore").write_text("*.log\n.venv/\n", encoding="utf-8")
        self.main = _commit(self.root, "a.txt")
        _git(self.root, "update-ref", "refs/remotes/origin/main", self.main)
        self.wt = tmp / "wt"
        _git(self.root, "worktree", "add", "-q", "-b", "feat", str(self.wt))
        self.head = _commit(self.wt, "feat.txt")
        self.pull: dict[str, Any] = {**READY, "headRefOid": self.head}
        self.merges: list[list[str]] = []
        self.merge_works = True

    def run(self, argv: list[str], **kwargs: Any) -> str:
        if argv[0] != "gh":
            done = subprocess.run(argv, capture_output=True, text=True)
            if done.returncode:
                raise OperationError(done.stderr.strip())
            return done.stdout
        if argv[1] == "auth":
            raise OperationError("sin esa cuenta")
        assert kwargs["cwd"] == str(self.root)  # a gh that picks the account by folder needs it
        if argv[1] == "api":
            return f"main {self.main}"
        if argv[2] == "list":
            return json.dumps([{"number": 7, **self.pull}] if self.pull else [])
        if argv[2] == "merge":
            self.merges.append(argv)
            if self.merge_works:
                self.pull["state"] = "MERGED"
            return ""
        return json.dumps(self.pull)

    def finish(self, **kwargs: Any) -> tuple[str, str]:
        (row,) = interface.worktrees_finish(root=str(self.root), **kwargs)
        return row["accion"], " | ".join(row["causas"])

    def branches(self) -> str:
        return _git(self.root, "for-each-ref", "--format=%(refname:short)", "refs/heads")


@pytest.fixture()
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Repo:
    found = Repo(tmp_path)
    monkeypatch.setattr(sincronia, "_run", found.run)
    monkeypatch.setattr(worktrees, "MERGE_WAIT", 0)
    return found


def test_without_apply_it_only_says_what_it_would_do(repo: Repo) -> None:
    assert repo.finish() == ("mergear y borrar", "PR #7 abierto")
    assert repo.wt.is_dir() and not repo.merges and "feat" in repo.branches()


def test_ready_pull_request_is_merged_and_its_worktree_removed(repo: Repo) -> None:
    assert repo.finish(apply=True)[0] == "mergeado y borrado"
    assert repo.merges == [["gh", "pr", "merge", "7", "--squash", "--match-head-commit", repo.head, "-R", SLUG]]
    assert not repo.wt.exists() and repo.branches() == "main"


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ({"isDraft": True}, "es borrador"),
        ({"baseRefName": "otra"}, "apunta a otra, no a main"),
        ({"mergeStateStatus": "DIRTY"}, "GitHub lo da por DIRTY"),
        ({"mergeStateStatus": "UNKNOWN"}, "GitHub lo da por UNKNOWN"),
        ({"statusCheckRollup": []}, "ningún check en verde"),
        ({"statusCheckRollup": [{"conclusion": "SUCCESS"}, {"conclusion": "FAILURE"}]}, "checks sin pasar"),
        ({"statusCheckRollup": [{"conclusion": "SUCCESS"}, {"status": "QUEUED"}]}, "checks sin pasar"),
    ],
)
def test_pull_request_that_is_not_ready_stays(repo: Repo, change: dict[str, Any], reason: str) -> None:
    repo.pull.update(change)
    action, causes = repo.finish(apply=True)
    assert action == "dejar" and reason in causes
    assert repo.wt.is_dir() and not repo.merges


def test_merge_that_github_only_queued_keeps_the_worktree(repo: Repo) -> None:
    repo.merge_works = False
    action, causes = repo.finish(apply=True)
    assert action == "falló" and "aún no integra" in causes
    assert repo.wt.is_dir() and "feat" in repo.branches()


def test_already_merged_is_removed_without_merging_again(repo: Repo) -> None:
    repo.pull["state"] = "MERGED"
    assert repo.finish(apply=True)[0] == "borrado"
    assert not repo.wt.exists() and not repo.merges


def _in_progress(repo: Repo) -> None:
    Path(_git(repo.wt, "rev-parse", "--absolute-git-dir"), "MERGE_HEAD").write_text(repo.head, encoding="utf-8")


@pytest.mark.parametrize(
    ("prepare", "reason"),
    [
        (lambda repo: (repo.wt / "nuevo.txt").write_text("x"), "1 archivos sin commitear"),
        (lambda repo: (repo.wt / "corrida.log").write_text("x"), "archivos ignorados por git: corrida.log"),
        (lambda repo: _git(repo.root, "worktree", "lock", str(repo.wt)), "bloqueado en git"),
        (_in_progress, "operación de git a medias (MERGE_HEAD)"),
    ],
)
@pytest.mark.parametrize("state", ["OPEN", "MERGED"])
def test_work_that_would_be_lost_keeps_the_worktree(repo: Repo, prepare: Any, reason: str, state: str) -> None:
    repo.pull["state"] = state
    prepare(repo)
    action, causes = repo.finish(apply=True)
    assert action == "dejar" and reason in causes
    assert repo.wt.is_dir() and not repo.merges


def test_caches_do_not_keep_the_worktree(repo: Repo) -> None:
    (repo.wt / ".venv").mkdir()
    (repo.wt / ".venv" / "x").write_text("x", encoding="utf-8")
    assert repo.finish(apply=True)[0] == "mergeado y borrado"


@pytest.mark.skipif(not os.path.isdir("/proc/self"), reason="needs /proc")
def test_worktree_in_use_by_a_process_stays(repo: Repo) -> None:
    process = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"], cwd=repo.wt)
    try:
        action, causes = repo.finish(apply=True)
    finally:
        process.kill()
        process.wait()
    assert action == "dejar" and f"proceso {process.pid}" in causes


def test_commit_after_the_merge_stays(repo: Repo) -> None:
    repo.pull["state"] = "MERGED"
    _commit(repo.wt, "despues.txt")
    assert repo.finish(apply=True)[0] == "dejar"
    assert repo.wt.is_dir()


def test_copy_of_the_base_is_removed_only_after_a_day(repo: Repo, monkeypatch: pytest.MonkeyPatch) -> None:
    repo.pull = {}
    _git(repo.wt, "reset", "-q", "--hard", repo.main)
    assert repo.finish(apply=True)[0] == "dejar"
    monkeypatch.setattr(sync_probe, "_age_days", lambda path: 1)
    assert repo.finish(apply=True) == ("borrado", "sin commits propios")
    assert not repo.wt.exists() and repo.branches() == "main"


def _submodule(repo: Repo, tmp: Path) -> Path:
    source = _init(tmp / "lib")
    _commit(source, "lib.txt")
    _git(repo.wt, "-c", "protocol.file.allow=always", "submodule", "--quiet", "add", str(source), "lib")
    repo.head = _commit(repo.wt, "con-lib.txt")
    repo.pull["headRefOid"] = repo.head
    return repo.wt / "lib"


def test_worktree_with_published_submodules_is_removed(repo: Repo, tmp_path: Path) -> None:
    _submodule(repo, tmp_path)
    assert repo.finish(apply=True) == ("mergeado y borrado", "PR #7 abierto")
    assert not repo.wt.exists()


def test_branch_that_exists_only_in_a_submodule_keeps_the_worktree(repo: Repo, tmp_path: Path) -> None:
    lib = _submodule(repo, tmp_path)
    _git(lib, "-c", "user.name=t", "-c", "user.email=t@x.invalid", "commit", "-q", "--allow-empty", "-m", "x")
    _git(lib, "branch", "solo-aqui")
    _git(lib, "reset", "-q", "--hard", "HEAD~1")
    action, causes = repo.finish(apply=True)
    assert action == "dejar" and "submódulo lib: commits sin subir" in causes


def test_ghost_record_is_dropped_and_its_branch_kept(repo: Repo) -> None:
    shutil.rmtree(repo.wt)
    assert repo.finish() == ("limpiar registro", "la carpeta ya no existe")
    assert repo.finish(apply=True)[0] == "registro limpiado"
    assert "feat" in repo.branches() and "wt" not in _git(repo.root, "worktree", "list")


def test_loose_commits_of_a_ghost_are_kept_in_a_branch(repo: Repo) -> None:
    _git(repo.wt, "checkout", "-q", "--detach")
    loose = _commit(repo.wt, "suelto.txt")
    shutil.rmtree(repo.wt)
    repo.finish(apply=True)
    assert _git(repo.root, "rev-parse", f"rescate/wt-{loose[:9]}") == loose


@pytest.mark.parametrize("prepare", ["staged", "locked"])
def test_ghost_that_still_holds_something_stays(repo: Repo, prepare: str) -> None:
    if prepare == "staged":
        (repo.wt / "a.txt").write_text("preparado", encoding="utf-8")
        _git(repo.wt, "add", "a.txt")
    else:
        _git(repo.root, "worktree", "lock", str(repo.wt))
    shutil.rmtree(repo.wt)
    assert repo.finish(apply=True)[0] == "dejar"
    assert str(repo.wt) in _git(repo.root, "worktree", "list")


def test_one_failure_does_not_stop_the_others(repo: Repo, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    ghost = tmp_path / "ido"
    _git(repo.root, "worktree", "add", "-q", "-b", "ido", str(ghost))
    shutil.rmtree(ghost)
    monkeypatch.setattr(worktrees._Finish, "_merge", lambda *_: (_ for _ in ()).throw(OperationError("rechazado")))
    rows = interface.worktrees_finish(root=str(repo.root), apply=True)
    assert {row["accion"] for row in rows} == {"falló", "registro limpiado"}


def test_only_takes_one_and_refuses_an_unknown_name(repo: Repo) -> None:
    assert repo.finish(only="wt")[0] == "mergear y borrar"
    with pytest.raises(OperationError, match="no hay un worktree 'nadie'"):
        repo.finish(only="nadie")


def test_repo_without_github_is_refused(repo: Repo) -> None:
    _git(repo.root, "remote", "remove", "origin")
    with pytest.raises(OperationError, match="no tiene un remoto de GitHub"):
        repo.finish()
