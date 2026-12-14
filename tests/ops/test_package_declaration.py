"""deskops as a package of sldb: its declaration (the `sldb.plugins` entry point) installed
by `sldb.api.install_package` -- or by name, `sldb stores install-package deskops` -- registers
the `MODEL_REFS` models and seeds the packaged views in a bare store, with no consumer
importing deskops internals; and `deskops init` (editable checkout or regular install)
goes through that same `install_package` and leaves the same store, with no link to an
owner store.
"""

from __future__ import annotations

import subprocess
import sys
from importlib.metadata import entry_points
from pathlib import Path

import sldb.api as api
from sldb.api.packages.discovery import discover_packages, normalize_plugin
from sldb.store.io import load_store_index

from deskops.core.models.registry import MODEL_REFS, PLUGIN, VIEW_MODEL_REF, package_declaration, view_seeds
from deskops.ops.bootstrap import SLDBBootstrap

VIEW_NAMES = {"board", "drawer", "inbox", "task"}


def _registered_names(root: Path) -> set[str]:
    return {model.name for model in load_store_index(root / ".sldb").models}


def _view_names(root: Path) -> set[str]:
    return {row["name"] for row in api.select_documents(root / ".sldb", {"model": "ViewDoc"})}


def test_the_declaration_is_the_package_as_data() -> None:
    declaration = package_declaration()
    assert declaration.name == "deskops"
    assert [model.ref for model in declaration.models] == [*MODEL_REFS.values(), VIEW_MODEL_REF]
    seeds = view_seeds()
    assert {seed.document["name"] for seed in seeds if seed.document} == VIEW_NAMES
    assert {seed.path for seed in seeds} == {f"views/{name}.md" for name in VIEW_NAMES}
    assert all(seed.mode == "managed" and seed.track and seed.document["model"] == "ViewDoc" for seed in seeds)


def test_the_entry_point_discovers_the_declaration() -> None:
    mine = [entry for entry in entry_points(group="sldb.plugins") if entry.name == "deskops"]
    assert mine and mine[0].value == "deskops.core.models.registry:PLUGIN"
    assert normalize_plugin("deskops", PLUGIN).declaration == package_declaration()
    assert "deskops" in [package.name for package in discover_packages()]


def test_install_package_arms_a_synthetic_store(tmp_path: Path) -> None:
    root = tmp_path / "bare"
    root.mkdir()

    report = api.install_package(root, package_declaration())

    assert report.seeds_conflicts == []
    entries = {model.name: model for model in load_store_index(root / ".sldb").models}
    assert set(MODEL_REFS) <= set(entries)
    assert all(entries[name].model_ref == ref for name, ref in MODEL_REFS.items())
    assert _view_names(root) == VIEW_NAMES
    assert [view["name"] for view in api.list_views(root / ".sldb")] == sorted(VIEW_NAMES)
    assert (root / "views" / "board.md").is_file()

    again = api.install_package(root, package_declaration())
    assert again.changed is False
    assert again.models_added == [] and again.seeds_added == [] and again.seeds_conflicts == []


def test_the_cli_installs_the_package_by_its_entry_point_name(tmp_path: Path) -> None:
    root = tmp_path / "bare"
    root.mkdir()
    sldb = Path(sys.executable).with_name("sldb")

    done = subprocess.run(
        [str(sldb), "stores", "install-package", "deskops", "--store", str(root), "--apply"],
        capture_output=True,
        text=True,
        cwd=root,
    )

    assert done.returncode == 0, done.stderr
    assert done.stdout.startswith("installed deskops:")
    assert set(MODEL_REFS) <= _registered_names(root)
    assert _view_names(root) == VIEW_NAMES


def test_init_installs_the_package(tmp_path: Path) -> None:
    """`deskops init`'s model registration is the package install: the same registered
    models and the same seeded views `install_package` leaves."""
    via_init = tmp_path / "via-init"
    via_init.mkdir()
    assert SLDBBootstrap().init_local_store(via_init) == 0

    via_package = tmp_path / "via-package"
    via_package.mkdir()
    api.install_package(via_package, package_declaration())

    assert _registered_names(via_init) == _registered_names(via_package)
    assert _view_names(via_init) == _view_names(via_package) == VIEW_NAMES
    assert (via_init / "views" / "board.md").is_file()


def test_init_from_an_editable_checkout_does_not_link_the_owner_store(tmp_path: Path, monkeypatch) -> None:
    """With a synthetic editable checkout (a deskops package dir carrying its own `.sldb`
    store), `init` still installs the package instead of linking that owner store: no
    link in store.yaml, the models are registered directly, listing documents with
    `include_linked` brings none of the owner's, and the seeded desk's board works."""
    import yaml

    owner_root = tmp_path / "owner"
    owner_root.mkdir()
    # The synthetic checkout is the deskops package dir: point the bootstrap's
    # package_pythonpath there, so an owner-linking init would find (and link)
    # owner_root/.sldb once it exists.
    monkeypatch.setattr("deskops.ops.bootstrap.package_pythonpath", lambda: str(owner_root))
    assert SLDBBootstrap().init_local_store(owner_root) == 0
    assert (owner_root / ".sldb").is_dir()

    root = tmp_path / "repo"
    root.mkdir()
    assert SLDBBootstrap().init_local_store(root) == 0

    declaration = yaml.safe_load((root / ".sldb" / "store.yaml").read_text(encoding="utf-8"))
    assert not declaration.get("links")
    assert all(not model.get("origin") for model in declaration["models"])
    store = root / ".sldb"
    assert api.store_links(store) == []
    entries = {model.name: model for model in load_store_index(store).models}
    assert all(entries[name].model_ref == ref and entries[name].origin is None for name, ref in MODEL_REFS.items())

    linked = api.select_documents(store, {"include_linked": True})
    assert linked and all(not str(row.get("export_id", "")).startswith("deskops:") for row in linked)

    from deskops.ops.desk_seed import seed_desk
    from deskops.surfaces.cli.commands.view import run_view

    seed_desk(root)
    board = run_view(root, "board")
    assert set(board["sections"]) == {"board", "tasks", "pills", "atoms", "evidence"}
