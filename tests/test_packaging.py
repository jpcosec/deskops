from __future__ import annotations

from pathlib import Path

from deskops.core import paths
from deskops.ops.bootstrap import MODEL_REFS, SLDBBootstrap


def test_package_pythonpath_is_the_directory_containing_deskops() -> None:
    package_parent = Path(paths.package_pythonpath())

    assert (package_parent / "deskops" / "paths.py").is_file()
    assert SLDBBootstrap().default_pythonpath() == paths.package_pythonpath()


def test_runtime_specs_and_faq_ship_inside_the_package() -> None:
    # The lifecycle has no spec file of its own: each ritual's RitualDoc is the only text
    # `deskops next` prints, and the edges are the packaged RelationDoc seeds.
    assert not paths.data_path("spec", "workflows", "task_lifecycle.yaml").exists()
    assert paths.data_path("data", "faq.md").is_file()
    # Artifact and field specs are the models now (``__artifact__`` and the fields).
    assert not paths.data_path("spec", "artifacts").exists()
    assert not paths.data_path("spec", "fields").exists()


def test_desk_declaration_and_templates_ship_inside_the_package() -> None:
    """The desk scaffold is package data (CC36): the declaration and every template it names."""
    import yaml

    from deskops.core.constants import CURRENT_DESK_FORMAT
    from deskops.ops.desk_seed import DESK_DATA_PATH, DESK_DECLARATION_PATH, DESK_TEMPLATES_PATH

    assert DESK_DECLARATION_PATH == paths.data_path("data", "desk_declaration.yaml")
    assert DESK_DECLARATION_PATH.is_file()
    declaration = yaml.safe_load(DESK_DECLARATION_PATH.read_text(encoding="utf-8"))
    templates = [seed["file"] for seed in declaration["seeds"] if "file" in seed]
    assert templates, "the declaration names file templates"
    for relative in templates:
        assert (DESK_DATA_PATH / relative).is_file(), relative
    lifecycle = [seed for seed in declaration["seeds"] if seed["path"].startswith("desk/lifecycle/")]
    assert all(seed["mode"] == "managed" for seed in lifecycle)
    # CC31: the lifecycle RelationDoc seeds (4 normal edges and the 9 manual alternative-close
    # edges, one per ritual) plus their RelationTypeDocs; CC32: one activation RuleDoc per type.
    relations = [seed for seed in lifecycle if seed["file"].startswith("lifecycle/")]
    rules = [seed for seed in lifecycle if seed["file"].startswith("rules/")]
    # 7 activation rules (CC32), 7 closeout rules plus the implicit-code one, 2 closeout field
    # alerts (CC33b) and 2 ADR rules.
    assert len(relations) == 20 and len(rules) == 19 and len(lifecycle) == 39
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
    from deskops.surfaces.cli.main import main

    root = tmp_path / "repo"
    root.mkdir()
    assert main(["init", str(root)]) == 0
    capsys.readouterr()

    assert main(["desk", "update", "--root", str(root)]) == 0
    assert "Desk is up to date." in capsys.readouterr().out


def test_ruff_is_configured_pinned_and_enforced_in_precommit_and_ci() -> None:
    """Lint/format are mandatory: one pinned ruff drives pyproject, pre-commit and the CI step."""
    import re
    import tomllib

    import yaml

    root = Path(__file__).resolve().parents[1]
    pyproject = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    ruff = pyproject["tool"]["ruff"]
    assert ruff["line-length"] == 120
    assert ruff["target-version"] == "py312"
    assert set(ruff["lint"]["select"]) == {"E", "F", "I", "UP", "B", "C901", "D100", "D104"}
    ignores = ruff["lint"]["per-file-ignores"]
    assert any(code.startswith("D") for code in ignores["tests/**"])
    # Every package module has its docstring: only the tests are exempt from the D rules.
    assert set(ignores) == {"tests/**"}

    dev = pyproject["project"]["optional-dependencies"]["dev"]
    pinned = [dep for dep in dev if dep.startswith("ruff==")]
    assert len(pinned) == 1, f"ruff must be pinned in [project.optional-dependencies] dev: {dev}"
    version = pinned[0].removeprefix("ruff==")

    pre_commit = yaml.safe_load((root / ".pre-commit-config.yaml").read_text(encoding="utf-8"))
    hooks = pre_commit["repos"][0]
    assert hooks["repo"] == "https://github.com/astral-sh/ruff-pre-commit"
    assert hooks["rev"] == f"v{version}"
    assert [hook["id"] for hook in hooks["hooks"]] == ["ruff", "ruff-format"]

    workflow = (root / ".github" / "workflows" / "tests.yml").read_text(encoding="utf-8")
    check_at = workflow.index("ruff check deskops tests")
    format_at = workflow.index("ruff format --check deskops tests")
    tests_at = workflow.index("python -m pytest tests -q")
    assert check_at < format_at < tests_at, "the ruff step must run before pytest"

    blame_revs = (root / ".git-blame-ignore-revs").read_text(encoding="utf-8")
    shas = [line.strip() for line in blame_revs.splitlines() if line.strip() and not line.startswith("#")]
    assert shas and all(re.fullmatch(r"[0-9a-f]{40}", sha) for sha in shas)
