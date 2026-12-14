"""`dispatch reap` integra la rama de un ejecutor que scion ya no lista."""

from __future__ import annotations

from deskops.runtime import dispatch
from tests.operations.test_dispatch import (  # noqa: F401, F811  env es fixture reutilizada y parametro a la vez
    TASK,
    _commit_in,
    _declare_tester_job,
    _git,
    _pending_testers,
    _start_executor,
    env,
)


def test_reap_integrates_executor_branch_when_scion_no_longer_lists_the_agent(
    env,  # noqa: F811  env: fixture importado, parametro inyectado
    monkeypatch,
    capsys,
) -> None:
    _declare_tester_job(env)
    name = _start_executor(env)
    worktree = env.root / ".worktrees" / name
    sha = _commit_in(worktree, "one.txt", "1")

    # Scion ya no lista al agente (p. ej. el reap anterior lo borró y falló
    # antes de integrar): la rama deskops/<name> quedó huérfana con un commit.
    env.agents()
    monkeypatch.setattr(dispatch, "_list_agents", lambda cfg: [])
    monkeypatch.setenv("DESKOPS_SCION_PYTEST_TMP", str(env.scion_tmp))

    assert dispatch.reap(env.root, TASK) == 0
    out = capsys.readouterr().out
    assert f"integrado 1 commit(s) de deskops/{name} en main" in out
    assert "encolado: dispatch-tester" in out
    assert _git(env.root, "rev-parse", "main") == sha
    assert _git(env.root, "branch", "--list", "deskops/*") == ""
    assert not worktree.exists()
    assert len(_pending_testers(env)) == 1
