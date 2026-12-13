"""The model registry table: every deskops model inherited from the owner store, by name.

Moved here from ``deskops.bootstrap`` (layer R3 in capas.md) so ``core`` consumers such as
``domain_tree`` do not import the ops-layer bootstrap. The ``deskops.models:`` ref strings are
kept verbatim: desks already registered with them must keep resolving.
"""

from __future__ import annotations

from deskops.core import models as deskops_models
from sldb import StructuredNLDoc

#: Base classes that are never registered as models in a store.
BASE_MODEL_NAMES = frozenset({"PrimitiveDoc", "OperationalArtifactDoc"})

#: Every deskops model is inherited from the owner store by name and model ref.
MODEL_REFS = {
    name: f"deskops.models:{name}"
    for name in deskops_models.__all__
    if name not in BASE_MODEL_NAMES
    and isinstance(getattr(deskops_models, name, None), type)
    and issubclass(getattr(deskops_models, name), StructuredNLDoc)
}
