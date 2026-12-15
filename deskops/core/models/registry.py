"""The model registry table: every deskops model, by name and `model_ref`.

Moved here from ``deskops.ops.bootstrap`` (layer R3 in capas.md) so ``core`` consumers such as
``domain_tree`` do not import the ops-layer bootstrap. The ref strings are
``deskops.core.models:<Name>`` for new registrations. The root ``deskops.models``
shim is kept only so stores still declaring the old ``deskops.models:<Name>``
refs keep resolving; see MIGRATE.md.
"""

from __future__ import annotations

from typing import Any

from deskops.core import models as deskops_models
from deskops.core.paths import data_path
from sldb import StructuredNLDoc

#: Base classes that are never registered as models in a store.
BASE_MODEL_NAMES = frozenset({"PrimitiveDoc", "OperationalArtifactDoc"})

#: Every deskops model is inherited from the owner store by name and model ref.
MODEL_REFS = {
    name: f"deskops.core.models:{name}"
    for name in deskops_models.__all__
    if name not in BASE_MODEL_NAMES
    and isinstance(getattr(deskops_models, name, None), type)
    and issubclass(getattr(deskops_models, name), StructuredNLDoc)
}

#: The sldb model the package's views are seeded as (their `data/views/*.md` files are ViewDocs).
VIEW_MODEL_REF = "sldb.models.notation_models:ViewDoc"

#: Where the view seeds land in a consumer store, relative to its project root.
VIEWS_SEED_DIR = "views"


def view_seeds() -> list[Any]:
    """One managed document seed per packaged view (`data/views/*.md`), payload validated by `ViewDoc`.

    The payload is the one sldb's own extraction reads from the file (title from its heading,
    description from its body), so the seeded copy renders back to the packaged file.
    """
    from sldb.api import Seed
    from sldb.models.notation.view_doc import ViewDoc
    from sldb.runtime.validation import extract_model_data

    seeds = []
    for path in sorted(data_path("data", "views").glob("*.md")):
        text = path.read_text(encoding="utf-8")
        payload = ViewDoc.model_validate(extract_model_data(ViewDoc, text)).model_dump(mode="json")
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
    """deskops as a package of sldb, as data: its models (`MODEL_REFS`) plus the view seeds.

    `sldb stores install-package deskops` (entry point `sldb.plugins` -> `PLUGIN` below)
    installs exactly this through `sldb.api.install_package`, which also seeds sldb's builtin
    relation types itself, so no consumer needs to import `MODEL_REFS` or locate
    `data/views/board.md` to arm a deskops store. `deskops init` goes through the same
    declaration -- editable checkout or regular install -- and never links an owner store.
    """
    from sldb.api import PackageDeclaration

    return PackageDeclaration(
        name="deskops",
        models=[*MODEL_REFS.values(), VIEW_MODEL_REF],
        seeds=view_seeds(),
    )


#: The `sldb.plugins` entry point contribution: the declaration, as data (`module:function` installs too).
PLUGIN = {"declaration": package_declaration}
