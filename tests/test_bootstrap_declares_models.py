"""``SLDBBootstrap._register_models`` declares the deskops models in ``store.yaml`` and builds the
store with ``sldb.api.build_store``; a store without ``store.yaml`` (the global ``~/.sldb``) gets one."""

from __future__ import annotations

from pathlib import Path

from sldb.api import DeclaredStore
from sldb.api import init_store
from sldb.store.io import load_store_index

from deskops.bootstrap import MODEL_REFS
from deskops.bootstrap import SLDBBootstrap


def test_registering_twice_on_a_store_without_store_yaml_declares_and_builds_it(tmp_path: Path) -> None:
    init_store(path=tmp_path)
    store = tmp_path / ".sldb"
    bootstrap = SLDBBootstrap()
    assert bootstrap._register_models(store) == 0
    assert set(MODEL_REFS) <= {model.name for model in load_store_index(store).models}

    # Every model registered and no store.yaml: the case of a global store made before.
    DeclaredStore.at(store).declaration_path().unlink()
    assert bootstrap._register_models(store) == 0
    assert DeclaredStore.at(store).declaration_path().is_file()
    assert set(MODEL_REFS) <= {model.name for model in load_store_index(store).models}
    assert len(load_store_index(store).predicates) >= 7
