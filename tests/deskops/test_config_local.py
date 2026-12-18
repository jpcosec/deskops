"""desk/config.json guarda solo lo que deskops lee; lo de máquina va a config.local.json."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from deskops import init_desk
from deskops.operations import interface
from deskops.operations._comun import _config
from deskops.operations.mantenimiento import _config_check


@pytest.fixture()
def desk(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    root = tmp_path / "proj"
    root.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=root, check=True, capture_output=True)
    init_desk(root)
    return root


def test_config_set_local_writes_a_nested_key_that_wins(desk: Path) -> None:
    interface.config_set("dispatch.roles.executor.harness", "claude", local=True, root=str(desk))
    local = json.loads((desk / "desk" / "config.local.json").read_text())
    assert local == {"dispatch": {"roles": {"executor": {"harness": "claude"}}}}
    assert _config(desk)["dispatch"]["roles"]["executor"]["harness"] == "claude"
    interface.config_set("queue_min_available_gb", "4", root=str(desk))
    assert json.loads((desk / "desk" / "config.json").read_text())["queue_min_available_gb"] == 4


def test_doctor_alerts_unread_keys_and_machine_values(desk: Path) -> None:
    config = desk / "desk" / "config.json"
    config.write_text(json.dumps({"project_identity": "p", "queue_jobs": {}, "dispatch": {"path": "/home/x/y"}}))
    alerts = _config_check(desk)[1]
    assert len(alerts) == 2
    assert any("queue_jobs" in alert for alert in alerts) and any("dispatch.path" in alert for alert in alerts)
    config.write_text(json.dumps({"project_identity": "p", "dispatch": {"project": "x"}}))
    assert _config_check(desk)[1] == []


def test_unset_and_localize(desk: Path) -> None:
    config = desk / "desk" / "config.json"
    config.write_text(
        json.dumps(
            {
                "project_identity": "p",
                "sandbox": {"a": 1},
                "dispatch": {"workspace": "/w", "project": "x"},
            }
        )
    )
    interface.config_unset("sandbox", root=str(desk))
    interface.config_localize("dispatch.workspace", root=str(desk))
    assert json.loads(config.read_text()) == {"project_identity": "p", "dispatch": {"project": "x"}}
    assert json.loads((desk / "desk" / "config.local.json").read_text()) == {"dispatch": {"workspace": "/w"}}
    assert _config(desk)["dispatch"] == {"project": "x", "workspace": "/w"}
