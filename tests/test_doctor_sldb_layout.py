from __future__ import annotations

from pathlib import Path

import pytest
from test_doctor_unmodeled_surfaces import _init_repo

from deskops.surfaces.cli.main import main


def _doctor(root: Path, capsys) -> tuple[int, str]:
    code = main(["doctor", "--root", str(root)])
    return code, capsys.readouterr().out


def _signal_runtime(root: Path) -> None:
    (root / ".sldb" / "runtime").mkdir(parents=True)


def _signal_journal(root: Path) -> None:
    (root / ".sldb" / "journal").write_text("x\n", encoding="utf-8")


def _signal_ignore_core(root: Path) -> None:
    gitignore = root / ".gitignore"
    gitignore.write_text(gitignore.read_text(encoding="utf-8") + "/.sldb/core/\n", encoding="utf-8")


def _signal_ignore_runtime(root: Path) -> None:
    gitignore = root / ".gitignore"
    gitignore.write_text(gitignore.read_text(encoding="utf-8") + ".sldb/runtime\n", encoding="utf-8")


def _ignore_line(line: str):
    def _signal(root: Path) -> None:
        gitignore = root / ".gitignore"
        gitignore.write_text(gitignore.read_text(encoding="utf-8") + line + "\n", encoding="utf-8")

    return _signal


_IGNORE_VARIANTS = [
    _ignore_line(f"{prefix}.sldb/{name}{suffix}")
    for prefix in ("", "/")
    for name in ("runtime",)
    for suffix in ("", "/", "/**", "/*")
]


@pytest.mark.parametrize("signal", [_signal_journal])
def test_each_old_layout_signal_is_an_error_with_the_remedy(tmp_path: Path, capsys, signal) -> None:
    root = tmp_path / "project"
    _init_repo(root, capsys)
    signal(root)
    code, out = _doctor(root, capsys)
    assert code == 1
    assert f"sldb stores migrate-layout --store {root / '.sldb'}" in out
    assert "Desk is healthy" not in out


@pytest.mark.parametrize(
    "signal",
    [_signal_runtime, _signal_ignore_runtime, *_IGNORE_VARIANTS],
)
def test_runtime_output_is_not_an_old_layout(tmp_path: Path, capsys, signal) -> None:
    """`.sldb/runtime/` is where a desk's graph snapshot is written (e.g. `make codigo-doc`):
    its existence, and ignoring that derived output, are not the old sldb layout."""
    root = tmp_path / "project"
    _init_repo(root, capsys)
    signal(root)
    (root / ".sldb" / "runtime" / "graphs").mkdir(parents=True, exist_ok=True)
    (root / ".sldb" / "runtime" / "graphs" / "desk.kg.json").write_text("{}\n", encoding="utf-8")
    code, out = _doctor(root, capsys)
    assert "migrate-layout" not in out
    assert "old .sldb layout" not in out


def test_ignoring_the_derived_index_is_not_an_old_layout(tmp_path: Path, capsys) -> None:
    """`.sldb/core/` holds sldb's derived SQLite index: ignoring it is the policy now."""
    root = tmp_path / "project"
    _init_repo(root, capsys)
    _signal_ignore_core(root)
    _, out = _doctor(root, capsys)
    assert "migrate-layout" not in out


def test_a_migrated_repo_has_no_layout_issue(tmp_path: Path, capsys) -> None:
    root = tmp_path / "project"
    _init_repo(root, capsys)
    _, out = _doctor(root, capsys)
    assert "migrate-layout" not in out


def test_init_refuses_an_old_layout_and_names_the_remedy(tmp_path: Path, capsys) -> None:
    root = tmp_path / "project"
    _init_repo(root, capsys)
    _signal_journal(root)
    capsys.readouterr()
    assert main(["init", str(root)]) != 0
    assert f"sldb stores migrate-layout --store {root / '.sldb'}" in capsys.readouterr().out


def test_init_in_a_repo_without_a_store_succeeds_even_with_an_old_gitignore_line(tmp_path: Path, capsys) -> None:
    root = tmp_path / "project"
    root.mkdir()
    (root / ".gitignore").write_text(".sldb/core/**\n", encoding="utf-8")
    assert main(["init", str(root)]) == 0
    assert (root / ".sldb").is_dir()


def test_init_accepts_a_runtime_output_directory(tmp_path: Path, capsys) -> None:
    root = tmp_path / "project"
    _init_repo(root, capsys)
    _signal_runtime(root)
    capsys.readouterr()
    assert main(["init", str(root)]) == 0
    assert "migrate-layout" not in capsys.readouterr().out


def test_init_message_format(tmp_path: Path, capsys) -> None:
    root = tmp_path / "project"
    _init_repo(root, capsys)
    _signal_journal(root)
    capsys.readouterr()
    assert main(["init", str(root)]) != 0
    out = capsys.readouterr().out
    assert f"old .sldb layout (.sldb/journal exists): run sldb stores migrate-layout --store {root / '.sldb'}" in out
