"""Generated artifacts are registered in the desk and doctor alerts the ones nobody uses."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from deskops import init_desk
from deskops.operations import interface
from deskops.operations.artefactos import _artifact_check


@pytest.fixture()
def desk(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    root = tmp_path / "proj"
    root.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=root, check=True, capture_output=True)
    init_desk(root)
    (root / "docs").mkdir()
    (root / "docs" / "informe.md").write_text("# informe\n", encoding="utf-8")
    return root


def test_a_complete_artifact_raises_no_alert(desk: Path) -> None:
    created = interface.add_artifact(
        "docs/informe.md",
        title="Informe",
        producer="agent:claude",
        consumer=["human:jp"],
        source=["desk/tasks"],
        ran=True,
        root=str(desk),
    )
    assert created["id"] == "artifact-informe" and created["last_run"]
    assert _artifact_check(desk) == ([], [], [])


def test_doctor_alerts_unread_never_run_and_missing_artifacts(desk: Path) -> None:
    interface.add_artifact("docs/informe.md", title="Sin lector", producer="agent:claude", root=str(desk))
    interface.add_artifact(
        "docs/no-esta.md", title="Perdido", producer="agent:claude", consumer=["human:jp"], ran=True, root=str(desk)
    )
    _, alerts, _ = _artifact_check(desk)
    assert alerts == [
        "artefacto artifact-perdido: no existe docs/no-esta.md",
        "artefacto artifact-sin-lector: nadie lo lee (bórralo o declara consumers);"
        " nunca corrió (deskops artifact ran)",
    ]
    interface.artifact_ran("sin-lector", root=str(desk))
    _, alerts, _ = _artifact_check(desk)
    assert "artefacto artifact-sin-lector: nadie lo lee (bórralo o declara consumers)" in alerts
