from __future__ import annotations

from pathlib import Path

from deskops import paths
from deskops.bootstrap import MODEL_REFS
from deskops.bootstrap import SLDBBootstrap


def test_package_pythonpath_is_the_directory_containing_deskops() -> None:
    package_parent = Path(paths.package_pythonpath())

    assert (package_parent / "deskops" / "paths.py").is_file()
    assert SLDBBootstrap().default_pythonpath() == paths.package_pythonpath()


def test_runtime_specs_and_faq_ship_inside_the_package() -> None:
    assert paths.data_path("spec", "workflows", "task_lifecycle.yaml").is_file()
    assert paths.data_path("data", "faq.md").is_file()
    # Artifact and field specs are the models now (``__artifact__`` and the fields).
    assert not paths.data_path("spec", "artifacts").exists()
    assert not paths.data_path("spec", "fields").exists()


def test_desk_declaration_and_templates_ship_inside_the_package() -> None:
    """The desk scaffold is package data (CC36): the declaration and every template it names."""
    import yaml

    from deskops.constants import CURRENT_DESK_FORMAT
    from deskops.desk_seed import DESK_DATA_PATH
    from deskops.desk_seed import DESK_DECLARATION_PATH
    from deskops.desk_seed import DESK_TEMPLATES_PATH

    assert DESK_DECLARATION_PATH == paths.data_path("data", "desk_declaration.yaml")
    assert DESK_DECLARATION_PATH.is_file()
    declaration = yaml.safe_load(DESK_DECLARATION_PATH.read_text(encoding="utf-8"))
    templates = [seed["file"] for seed in declaration["seeds"] if "file" in seed]
    assert templates, "the declaration names file templates"
    for relative in templates:
        assert (DESK_DATA_PATH / relative).is_file(), relative
    lifecycle = [seed for seed in declaration["seeds"] if seed["path"].startswith("desk/lifecycle/")]
    assert all(seed["mode"] == "managed" for seed in lifecycle)
    # CC31: the six lifecycle RelationDoc seeds; CC32: one activation RuleDoc per factory task type.
    relations = [seed for seed in lifecycle if seed["file"].startswith("lifecycle/")]
    rules = [seed for seed in lifecycle if seed["file"].startswith("rules/")]
    # 7 activation rules (CC32), 7 closeout rules and 2 closeout field alerts (CC33b).
    assert len(relations) == 8 and len(rules) == 16 and len(lifecycle) == 24
    config = yaml.safe_load((DESK_TEMPLATES_PATH / "config.json").read_text(encoding="utf-8"))
    assert config["versions"]["desk_format"] == CURRENT_DESK_FORMAT

    package_data = Path(paths.package_pythonpath()) / "pyproject.toml"
    text = package_data.read_text(encoding="utf-8")
    assert (
        '"data/templates/**/*"' in text and '"data/lifecycle/**/*"' in text and '"data/desk_declaration.yaml"' in text
    )
    assert '"data/rules/**/*"' in text, "the activation rule templates (CC32) must ship in the wheel"


def test_packaged_faq_matches_the_human_copy() -> None:
    repo_faq = Path(__file__).resolve().parents[1] / "docs" / "faq.md"

    assert paths.data_path("data", "faq.md").read_text(encoding="utf-8") == repo_faq.read_text(encoding="utf-8")


def test_register_models_falls_back_when_no_owner_store_is_installed(tmp_path: Path, monkeypatch, capsys) -> None:
    monkeypatch.setattr(SLDBBootstrap, "_deskops_owner_store", lambda self: None)
    root = tmp_path / "repo"
    root.mkdir()

    assert SLDBBootstrap().init_local_store(root) == 0

    from sldb.store.io import load_store_index

    entries = {entry.name: entry for entry in load_store_index(root / ".sldb").models}
    for name, model_ref in MODEL_REFS.items():
        assert entries[name].origin is None
        assert entries[name].model_ref == model_ref
    assert "registering the models directly" in capsys.readouterr().out


def test_desk_update_is_clean_with_directly_registered_models(tmp_path: Path, monkeypatch, capsys) -> None:
    monkeypatch.setattr(SLDBBootstrap, "_deskops_owner_store", lambda self: None)
    from deskops.cli.main import main

    root = tmp_path / "repo"
    root.mkdir()
    assert main(["init", str(root)]) == 0
    capsys.readouterr()

    assert main(["desk", "update", "--root", str(root)]) == 0
    assert "Desk is up to date." in capsys.readouterr().out
