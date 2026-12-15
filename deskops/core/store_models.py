"""Reading the model entries a store already registered in its ``store.yaml`` index.

Moved here from ``SLDBBootstrap._registered_model_entries`` (layer R3 in capas.md) so core
services can ask which models a desk store declares without importing the ops-layer bootstrap.
``bootstrap`` keeps its method for its existing callers.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any


def registered_model_entries(store_path: Path) -> dict[str, Any]:
    """The models registered in the store at ``store_path``, keyed by model name."""
    from sldb.api import registered_models

    try:
        return {m.name: m for m in registered_models(store_path)}
    except Exception as exc:
        raise RuntimeError(str(exc)) from exc
