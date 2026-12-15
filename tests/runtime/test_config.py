import json
from pathlib import Path

import pytest

from deskops.core.config import DeskConfig
from deskops.core.constants import CURRENT_DESK_FORMAT
from deskops.surfaces.cli.main import main


def test_load_desk_config_defaults(tmp_path: Path):
    desk = tmp_path / "desk"
    desk.mkdir()
    config = DeskConfig.load(desk)
    assert config.project_identity == "unknown-project"
    assert config.versions.desk_format == CURRENT_DESK_FORMAT
    assert not config.sandbox.enabled


def test_load_desk_config_from_json(tmp_path: Path):
    desk = tmp_path / "desk"
    desk.mkdir()
    (desk / "config.json").write_text("""
    {
        "project_identity": "test-repo",
        "sandbox": {
            "enabled": true,
            "sandbox_root": "/tmp/test"
        }
    }
    """)
    config = DeskConfig.load(desk)
    assert config.project_identity == "test-repo"
    assert config.sandbox.enabled is True
    assert config.sandbox.sandbox_root == "/tmp/test"


def test_load_desk_config_local_override(tmp_path: Path):
    desk = tmp_path / "desk"
    desk.mkdir()
    (desk / "config.json").write_text("""
    {
        "project_identity": "test-repo",
        "sandbox": {
            "enabled": false,
            "sandbox_root": "/tmp/test"
        }
    }
    """)
    (desk / "config.local.json").write_text("""
    {
        "sandbox": {
            "enabled": true
        }
    }
    """)
    config = DeskConfig.load(desk)
    assert config.project_identity == "test-repo"
    assert config.sandbox.enabled is True
    assert config.sandbox.sandbox_root == "/tmp/test"


def test_load_desk_config_deep_merges_nested_versions(tmp_path: Path):
    desk = tmp_path / "desk"
    desk.mkdir()
    (desk / "config.json").write_text("""
    {
        "versions": {
            "desk_format": "1.0.0",
            "model_version": "1.0.0"
        }
    }
    """)
    (desk / "config.local.json").write_text("""
    {
        "versions": {
            "model_version": "2.0.0"
        }
    }
    """)

    config = DeskConfig.load(desk)

    assert config.versions.desk_format == CURRENT_DESK_FORMAT
    assert config.versions.model_version == "2.0.0"


def test_load_desk_config_surfaces_malformed_json_warning(tmp_path: Path):
    desk = tmp_path / "desk"
    desk.mkdir()
    (desk / "config.json").write_text('{"sandbox": {"enabled": true}')

    with pytest.warns(UserWarning, match="Failed to parse desk config"):
        config = DeskConfig.load(desk)

    assert config.has_load_warnings is True
    assert config.load_warnings
    assert config.sandbox.enabled is False


def test_load_takes_identity_from_config_local_json(tmp_path: Path) -> None:
    (tmp_path / "config.json").write_text('{"project_identity": "x"}', encoding="utf-8")
    (tmp_path / "config.local.json").write_text(
        '{"identity": {"scion_project": "p", "agent": "a", "wake": true}}', encoding="utf-8"
    )

    config = DeskConfig.load(tmp_path)

    assert config.identity is not None
    assert (config.identity.scion_project, config.identity.agent, config.identity.wake) == ("p", "a", True)
    assert config.identity.command[:3] == ["scion", "message", "--wake"]


def test_config_set_local_writes_a_nested_key_that_load_takes_over_config_json(tmp_path: Path, capsys) -> None:
    desk = tmp_path / "desk"
    desk.mkdir()
    versioned = '{"project_identity": "x", "sandbox": {"enabled": false, "sandbox_root": "/tmp/seed"}}'
    (desk / "config.json").write_text(versioned, encoding="utf-8")
    assert main(["config", "set", "--local", "sandbox.sandbox_root", "/mnt/ssd/work", "--root", str(tmp_path)]) == 0
    assert "sandbox.sandbox_root" in capsys.readouterr().out
    assert json.loads((desk / "config.local.json").read_text(encoding="utf-8")) == {
        "sandbox": {"sandbox_root": "/mnt/ssd/work"}
    }
    assert (desk / "config.json").read_text(encoding="utf-8") == versioned
    loaded = DeskConfig.load(desk)
    assert loaded.project_identity == "x"
    assert loaded.sandbox.sandbox_root == "/mnt/ssd/work"


def test_config_set_local_parses_json_values(tmp_path: Path, capsys) -> None:
    desk = tmp_path / "desk"
    desk.mkdir()
    (desk / "config.json").write_text('{"project_identity": "x"}', encoding="utf-8")
    assert main(["config", "set", "--local", "queue_min_available_gb", "4", "--root", str(tmp_path)]) == 0
    capsys.readouterr()
    assert DeskConfig.load(desk).queue_min_available_gb == 4


def test_config_set_local_rejects_bad_input_and_leaves_both_files(tmp_path: Path, capsys) -> None:
    desk = tmp_path / "desk"
    desk.mkdir()
    versioned = '{"project_identity": "x"}'
    (desk / "config.json").write_text(versioned, encoding="utf-8")
    for argv in (
        ["config", "set", "sandbox.sandbox_root", "/mnt/ssd/work"],  # without --local
        ["config", "set", "--local", "bogus.field", "1"],
        ["config", "set", "--local", "sandbox.bogus", "1"],
        ["config", "set", "--local", "queue_min_available_gb", '"abc"'],
        ["config", "set", "--local", "sandbox..enabled", "true"],
    ):
        assert main([*argv, "--root", str(tmp_path)]) == 2, argv
        capsys.readouterr()
        assert not (desk / "config.local.json").exists()
        assert (desk / "config.json").read_text(encoding="utf-8") == versioned


def test_config_set_shared_writes_versioned_config_and_closeout_accepts_go_test_without_local(
    tmp_path: Path, capsys
) -> None:
    from deskops.core.closeout_gates import CloseoutGatesService

    desk = tmp_path / "desk"
    desk.mkdir()
    (desk / "config.json").write_text('{"project_identity": "x"}', encoding="utf-8")
    assert main(["config", "set", "--shared", "closeout_test_patterns", '["*_test.go"]', "--root", str(tmp_path)]) == 0
    assert "closeout_test_patterns" in capsys.readouterr().out
    assert json.loads((desk / "config.json").read_text(encoding="utf-8")) == {
        "project_identity": "x",
        "closeout_test_patterns": ["*_test.go"],
    }
    assert not (desk / "config.local.json").exists()
    # Otro checkout: solo el config.json versionado, sin config.local.json.
    other = tmp_path / "other"
    (other / "desk").mkdir(parents=True)
    (other / "desk" / "config.json").write_text((desk / "config.json").read_text(encoding="utf-8"), encoding="utf-8")
    (other / "foo_test.go").write_text("package x\n", encoding="utf-8")
    assert CloseoutGatesService(other).reference_points_to_test("foo_test.go")
    # config.local.json sigue ganando sobre el versionado cuando existe.
    (desk / "config.local.json").write_text('{"closeout_test_patterns": ["local_only.go"]}', encoding="utf-8")
    assert DeskConfig.load(desk).closeout_test_patterns == ["local_only.go"]


def test_config_set_shared_rejects_bad_input_and_versioned_values(tmp_path: Path, capsys) -> None:
    desk = tmp_path / "desk"
    desk.mkdir()
    versioned = '{"project_identity": "x"}'
    (desk / "config.json").write_text(versioned, encoding="utf-8")
    for argv in (
        ["config", "set", "--local", "--shared", "closeout_test_patterns", '["*_test.go"]'],
        ["config", "set", "--shared", "bogus.field", "1"],
        ["config", "set", "--shared", "queue_min_available_gb", '"abc"'],
        ["config", "set", "--shared", "sandbox.sandbox_root", "/mnt/ssd/work"],  # machine path: --local
        ["config", "set", "--shared", "closeout_test_patterns", '["/abs/*_test.go"]'],
    ):
        assert main([*argv, "--root", str(tmp_path)]) == 2, argv
        capsys.readouterr()
        assert not (desk / "config.local.json").exists()
        assert (desk / "config.json").read_text(encoding="utf-8") == versioned


def test_unowned_target_comes_from_config_local_json(tmp_path: Path) -> None:
    assert DeskConfig.load(tmp_path).unowned_target is None
    (tmp_path / "config.local.json").write_text('{"unowned_target": "governance"}', encoding="utf-8")

    assert DeskConfig.load(tmp_path).unowned_target == "governance"


def test_a_checkout_without_config_local_still_loads_and_dispatch_names_what_is_missing(tmp_path: Path) -> None:
    """The machine-local dispatch and integrate keys live in the unversioned config.local.json:
    a checkout on a machine without it loads its desk config (every command needs that), and
    only dispatch and integrate refuse, naming the missing keys."""
    from deskops.core.errors import UsageError
    from deskops.runtime.dispatch import _dispatch_config

    desk = tmp_path / "desk"
    desk.mkdir()
    role = {"role": "r", "harness": "pi", "model_alias": "m"}
    (desk / "config.json").write_text(
        json.dumps(
            {
                "dispatch": {"runtime": "scion", "project": "p", "roles": {"executor": role, "tester": role}},
                "integrate": {"remote_url": "origin", "branch": "main"},
            }
        ),
        encoding="utf-8",
    )

    config = DeskConfig.load(desk)
    assert config.dispatch.missing_runtime_fields() == ["workspace", "templates_dir", "context_file"]
    assert config.integrate.suite is None
    with pytest.raises(UsageError, match="workspace, templates_dir, context_file"):
        _dispatch_config(tmp_path)
