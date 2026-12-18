"""deskops as a package of sldb, as data."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from sldb.api import Seed, StructuredNLDoc

from . import __all__ as _all
from . import __dict__ as _namespace

#: Base classes that are never registered as models in a store.
BASE_MODEL_NAMES = frozenset({"PrimitiveDoc", "OperationalArtifactDoc"})

MODEL_REFS = {
    name: f"deskops.models:{name}"
    for name in _all
    if name not in BASE_MODEL_NAMES
    and isinstance(_namespace.get(name), type)
    and issubclass(_namespace[name], StructuredNLDoc)
}

VIEW_MODEL_REF = "sldb.models.notation_models:ViewDoc"
VIEWS_SEED_DIR = "desk/views"
DATA_DIR = Path(__file__).resolve().parents[1] / "data"


def view_seeds() -> list[Any]:
    """One managed document seed per packaged view (``data/views/*.md``), validated by ``ViewDoc``."""
    from sldb.api import ViewDoc, extract_payload

    seeds = []
    for path in sorted((DATA_DIR / "views").glob("*.md")):
        payload = ViewDoc.model_validate(extract_payload(ViewDoc, path.read_text(encoding="utf-8"))).model_dump(
            mode="json"
        )
        seeds.append(
            Seed(
                path=f"{VIEWS_SEED_DIR}/{path.name}",
                mode="managed",
                document={"model": "ViewDoc", "name": payload["name"], "payload": payload},
                track=True,
            )
        )
    return seeds


def package_declaration() -> Any:
    """The package declaration ``install_package`` consumes: models, view seeds, builtin relation types."""
    from sldb.api import PackageDeclaration

    from .task_types import task_type_declarations

    return PackageDeclaration(
        name="deskops",
        models=[*MODEL_REFS.values(), VIEW_MODEL_REF],
        declared_models=task_type_declarations(),
        seeds=view_seeds(),
    )


#: The plugin contribution, as data (`module:function` installs too). Not registered as an
#: entry point: the old package owns the ``deskops`` entry point until the R8 cut.
PLUGIN = {"declaration": package_declaration}
