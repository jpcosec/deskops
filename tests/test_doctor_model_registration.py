from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

from deskops.core.paths import package_pythonpath
from deskops.ops.bootstrap import MODEL_REFS
from deskops.ops.desk_seed import seed_desk
from deskops.surfaces.cli.main import main


def _init_repo(root: Path, capsys) -> None:
    root.mkdir()
    assert main(["init", str(root)]) == 0
    capsys.readouterr()


def _mock_registered_missing(monkeypatch, missing: str) -> None:
    registered = set(MODEL_REFS) - {missing}
    monkeypatch.setattr(
        "deskops.surfaces.cli.commands.doctor.SLDBBootstrap._registered_model_names",
        lambda self, store: registered,
    )


def test_doctor_reports_unregistered_models_with_proposal(tmp_path: Path, monkeypatch, capsys) -> None:
    root = tmp_path / "project"
    _init_repo(root, capsys)
    _mock_registered_missing(monkeypatch, "StepDoc")

    assert main(["doctor", "--root", str(root)]) == 1
    out, _ = capsys.readouterr()
    assert "Unregistered models: StepDoc" in out
    assert "deskops desk update --apply" in out
    assert "Run with --repair to attempt automatic fixes." in out


def test_doctor_skips_model_check_when_index_unreadable(tmp_path: Path, monkeypatch, capsys) -> None:
    root = tmp_path / "project"
    _init_repo(root, capsys)

    def _boom(self, store):  # type: ignore[no-untyped-def]
        raise RuntimeError("broken index")

    monkeypatch.setattr(
        "deskops.surfaces.cli.commands.doctor.SLDBBootstrap._registered_model_names",
        _boom,
    )

    assert main(["doctor", "--root", str(root)]) == 1
    out, _ = capsys.readouterr()
    assert "Could not read the local .sldb store index; unregistered-model check skipped." in out
    assert "Unregistered models:" not in out


def test_doctor_skips_model_check_without_store(tmp_path: Path, capsys) -> None:
    root = tmp_path / "project"
    root.mkdir()
    seed_desk(root)

    assert main(["doctor", "--root", str(root)]) == 1
    out, _ = capsys.readouterr()
    assert "SLDB store check crashed" in out
    assert "Unregistered models:" not in out


def _git(root: Path, *argv: str) -> None:
    result = subprocess.run(["git", *argv], cwd=root, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_init_registers_every_deskops_model(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    root.mkdir()
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "test@example.com")
    _git(root, "config", "user.name", "Test")
    (root / "seed.txt").write_text("seed\n", encoding="utf-8")
    _git(root, "add", "seed.txt")
    _git(root, "commit", "-q", "-m", "seed")

    env = {**os.environ, "HOME": str(tmp_path / "home")}
    result = subprocess.run(
        [sys.executable, "-m", "deskops", "init", str(root)],
        cwd=root,
        capture_output=True,
        text=True,
        env=env,
    )
    assert result.returncode == 0, result.stderr or result.stdout

    from sldb.api import registered_models

    names = {entry.name for entry in registered_models(root / ".sldb")}
    from deskops.ops.bootstrap import MODEL_REFS

    expected = set(MODEL_REFS) | {
        "RelationTypeDoc",
        "RelationDoc",
        "RuleDoc",
    }  # sldb models: lifecycle graph (CC31), activation rules (CC32)
    assert names == expected


def test_doctor_repair_registers_missing_models_idempotently(tmp_path: Path, monkeypatch, capsys) -> None:
    root = tmp_path / "project"
    _init_repo(root, capsys)
    _mock_registered_missing(monkeypatch, "StepDoc")

    assert main(["doctor", "--root", str(root), "--repair"]) == 0
    out, _ = capsys.readouterr()
    assert "Registered missing models: StepDoc" in out

    assert main(["doctor", "--root", str(root), "--repair"]) == 0
    out, _ = capsys.readouterr()
    assert "Registered missing models: StepDoc" in out


def _deskops_link(root: Path) -> dict:
    from sldb.api import store_links

    return next(link for link in store_links(root / ".sldb") if link["name"] == "deskops")


def _point_deskops_link_at(root: Path, target: Path) -> None:
    from sldb.api import link_store

    link_store(root / ".sldb", target, "deskops", replace=True)


def _sldb_stores_check(store: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "sldb", "stores", "check", "--store", str(store), "--quiet"],
        capture_output=True,
        text=True,
        env={**os.environ},
    )


def _delete_deskops_link_target(root: Path, tmp_path: Path) -> Path:
    from sldb.api import init_store

    deleted = tmp_path / "deleted" / ".sldb"
    (tmp_path / "deleted").mkdir()
    init_store(tmp_path / "deleted")
    _point_deskops_link_at(root, deleted)
    shutil.rmtree(tmp_path / "deleted")
    return deleted


def test_init_repairs_a_broken_deskops_link(tmp_path: Path, capsys, monkeypatch) -> None:
    """A link whose path is gone and that sldb cannot resolve by name is replaced.

    Current sldb resolves a missing path by the store's name, so the broken status is
    simulated: `store_links` reports `missing` while the stored path does not exist.
    """
    import sldb.api

    root = tmp_path / "repo"
    _init_repo(root, capsys)
    owner = (Path(package_pythonpath()) / ".sldb").resolve()
    deleted = _delete_deskops_link_target(root, tmp_path)
    real_store_links = sldb.api.store_links

    def unresolved_store_links(store_path):
        links = []
        for link in real_store_links(store_path):
            if link["name"] == "deskops" and not (Path(store_path).parent / link["path"]).exists():
                link = {**link, "resolved": str(deleted), "status": "missing", "by": "path"}
            links.append(link)
        return links

    monkeypatch.setattr(sldb.api, "store_links", unresolved_store_links)

    assert main(["init", str(root)]) == 0
    out, _ = capsys.readouterr()
    assert "Replaced broken 'deskops' link" in out
    assert (root / _deskops_link(root)["path"]).resolve() == owner

    check = _sldb_stores_check(root / ".sldb")
    assert check.returncode == 0, check.stdout + check.stderr


def test_init_leaves_a_deskops_link_with_a_stale_path_that_resolves_by_name(tmp_path: Path, capsys) -> None:
    """With name resolution (sldb #3) a missing path that resolves to the owner is not broken."""
    from sldb.api import store_links

    root = tmp_path / "repo"
    _init_repo(root, capsys)
    owner = (Path(package_pythonpath()) / ".sldb").resolve()
    _delete_deskops_link_target(root, tmp_path)

    assert main(["init", str(root)]) == 0
    out, _ = capsys.readouterr()
    assert "Replaced broken" not in out
    assert "already links" not in out

    link = next(link for link in store_links(root / ".sldb") if link["name"] == "deskops")
    assert link["status"] == "ok"
    assert Path(link["resolved"]) == owner

    check = _sldb_stores_check(root / ".sldb")
    assert check.returncode == 0, check.stdout + check.stderr


def test_init_leaves_a_healthy_deskops_link_to_another_store(tmp_path: Path, capsys) -> None:
    root = tmp_path / "repo"
    _init_repo(root, capsys)
    other = tmp_path / "other"
    _init_repo(other, capsys)
    other_store = (other / ".sldb").resolve()

    _point_deskops_link_at(root, other_store)

    assert main(["init", str(root)]) == 0
    out, _ = capsys.readouterr()
    assert "already links 'deskops'" in out
    assert (root / _deskops_link(root)["path"]).resolve() == other_store
