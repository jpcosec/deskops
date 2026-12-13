"""Aceptación de init y bootstrap: el scaffold y el store global que dejan en disco."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from conftest import CLI, Desk


def test_init_scaffolds_a_working_desk(tmp_path: Path, template_home: Path) -> None:
    root = tmp_path / "fresh"
    root.mkdir()
    env = {**os.environ, "HOME": str(template_home)}
    (root / "seed.txt").write_text("seed\n", encoding="utf-8")

    result = subprocess.run([*CLI, "init", "."], cwd=root, capture_output=True, text=True, env=env)

    assert result.returncode == 0, result.stdout + result.stderr
    assert (root / "desk" / "config.json").is_file()
    assert (root / ".sldb" / "store.yaml").is_file()
    assert list((root / "desk" / "lifecycle").glob("*.md"))
    # Y el desk recién creado es usable de inmediato, sin bootstrap previo.
    desk = Desk(root)
    task_id = desk.add_task("After init", references=["https://example.com/x"])
    assert (root / "desk" / "tasks" / f"{task_id}.md").is_file()


def test_bootstrap_registers_the_models_in_the_global_store(tmp_path: Path) -> None:
    home = tmp_path / "boot-home"
    home.mkdir()
    env = {**os.environ, "HOME": str(home)}

    result = subprocess.run(
        [sys.executable, "-m", "deskops", "bootstrap"], cwd=tmp_path, capture_output=True, text=True, env=env
    )

    assert result.returncode == 0, result.stdout + result.stderr
    store_yaml = (home / ".sldb" / "store.yaml").read_text(encoding="utf-8")
    assert "TaskDoc" in store_yaml
    assert "Global deskops model registry is ready." in result.stdout


def test_bootstrap_twice_without_store_yaml_redeclares_and_rebuilds_the_global_store(tmp_path: Path) -> None:
    """El caso que la aceptación simple no cubría: un store global ya registrado y construido
    al que le falta `store.yaml` (el store global armado antes de declarar) vuelve a declarar
    y construir al pasar bootstrap de nuevo, sin duplicar los modelos."""
    home = tmp_path / "boot-home"
    home.mkdir()
    env = {**os.environ, "HOME": str(home)}

    def bootstrap() -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-m", "deskops", "bootstrap"], cwd=tmp_path, capture_output=True, text=True, env=env
        )

    first = bootstrap()
    assert first.returncode == 0, first.stdout + first.stderr
    store_yaml_path = home / ".sldb" / "store.yaml"
    assert store_yaml_path.is_file()
    # Como el store global armado antes de declarar: índice construido, sin store.yaml.
    store_yaml_path.unlink()

    second = bootstrap()
    assert second.returncode == 0, second.stdout + second.stderr
    assert "Global deskops model registry is ready." in second.stdout
    store_yaml = store_yaml_path.read_text(encoding="utf-8")
    assert "TaskDoc" in store_yaml
    # Y el store rearmado lo acepta sldb.
    check = subprocess.run(
        [sys.executable, "-m", "sldb", "stores", "check", "--store", str(home / ".sldb")],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        env=env,
    )
    assert check.returncode == 0, check.stdout + check.stderr
    assert "PASS" in check.stdout
