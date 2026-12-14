from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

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
        "ViewDoc",
    }  # sldb models: lifecycle graph (CC31), activation rules (CC32), packaged views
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


def test_init_neither_creates_nor_touches_a_deskops_link(tmp_path: Path, capsys) -> None:
    """`init` registers the models with `install_package` and never manages a `deskops`
    link: it does not create one (not even from an editable checkout), and a link the
    user placed by hand is left exactly as it is."""
    from sldb.api import store_links

    root = tmp_path / "repo"
    _init_repo(root, capsys)
    assert all(link["name"] != "deskops" for link in store_links(root / ".sldb"))

    other = tmp_path / "other"
    _init_repo(other, capsys)
    other_store = (other / ".sldb").resolve()
    _point_deskops_link_at(root, other_store)

    assert main(["init", str(root)]) == 0
    out, _ = capsys.readouterr()
    assert "already links" not in out and "Replaced broken" not in out
    assert (root / _deskops_link(root)["path"]).resolve() == other_store

    check = _sldb_stores_check(root / ".sldb")
    assert check.returncode == 0, check.stdout + check.stderr
