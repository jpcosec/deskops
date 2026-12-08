"""Compile `deskops` Kimun packages (`deskops/onto` Ring 1 and `deskops/readers` Ring 3) cleanly."""

from __future__ import annotations

import hashlib
import inspect
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SLDB_KIMUN_SRC = REPO_ROOT.parent / "sldb-wt-kimun" / "src"

if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if SLDB_KIMUN_SRC.is_dir() and str(SLDB_KIMUN_SRC) not in sys.path:
    sys.path.insert(0, str(SLDB_KIMUN_SRC))

import deskops.models as desk_models_mod  # noqa: E402
from sldb.models import StructuredNLDoc  # noqa: E402
from sldb.models.kimun_compiler import (  # noqa: E402
    CompiledPackage,
    compile_models_to_package,
    write_compiled_package,
)


def discover_deskops_models() -> list[type[StructuredNLDoc]]:
    """Return all `StructuredNLDoc` subclasses exported by `deskops.models` sorted by name."""
    classes: set[type[StructuredNLDoc]] = set()
    for name in dir(desk_models_mod):
        obj = getattr(desk_models_mod, name)
        if inspect.isclass(obj) and issubclass(obj, StructuredNLDoc) and obj is not StructuredNLDoc:
            classes.add(obj)
    return sorted(classes, key=lambda c: c.__name__)


def compile_deskops_onto() -> CompiledPackage:
    """Compile all 26 `deskops.models` classes into the deterministic Ring 1 `deskops/onto` package."""
    return compile_models_to_package(
        discover_deskops_models(),
        pkg_id="deskops/onto",
        context="deskops.onto",
        version="0.1.0",
        iri="urn:kimun:pkg:deskops:onto:",
        default_prefix="deskops",
    )


def render_readers_manifest(readers_entry_path: Path) -> str:
    """Build Ring 3 `deskops/readers` `pkg.edn` pinned to `readers_entry_path`'s SHA-256."""
    sha = hashlib.sha256(readers_entry_path.read_bytes()).hexdigest()
    provides = " ".join(
        [
            "deskops/tasks",
            "deskops/atoms",
            "deskops/board",
            "deskops/contexts",
            "deskops/drawer-tasks",
            "deskops/inbox",
            "deskops/lifecycle",
            "deskops/materializations",
            "deskops/registry",
            "deskops/reviews",
            "deskops/rituals",
            "deskops/roles",
            "deskops/runs",
            "deskops/runtimes",
            "deskops/sections",
            "deskops/views",
        ]
    )
    return (
        '{:id deskops/readers, '
        ':ring 3, '
        ':version "0.1.0", '
        ':requires {deskops/onto "0.1.0", vocab/rdf "1.0.0", vocab/rdfs "1.0.0"}, '
        f':provides {{:projections [{provides}], :views [deskops/desk-board deskops/desk-tasks]}}, '
        ':entry "src/deskops/readers.clj", '
        f':sha256 "{sha}"}}\n'
    )


def main() -> None:
    """Materialize `kimun/packages/deskops/onto` and update `kimun/packages/deskops/readers/pkg.edn`."""
    onto_pkg = compile_deskops_onto()
    onto_dir = REPO_ROOT / "kimun" / "packages" / "deskops" / "onto"
    write_compiled_package(onto_pkg, onto_dir)

    readers_dir = REPO_ROOT / "kimun" / "packages" / "deskops" / "readers"
    readers_entry = readers_dir / "src" / "deskops" / "readers.clj"
    if not readers_entry.is_file():
        raise FileNotFoundError(f"Expected Ring 3 entry at {readers_entry}")
    readers_manifest = render_readers_manifest(readers_entry)
    (readers_dir / "pkg.edn").write_text(readers_manifest, encoding="utf-8")

    print(
        json.dumps(
            {
                "onto": {
                    "pkg_id": onto_pkg.pkg_id,
                    "models": len(onto_pkg.models),
                    "sha256": onto_pkg.sha256,
                    "lost": len(onto_pkg.lost),
                },
                "readers": {
                    "pkg_id": "deskops/readers",
                    "sha256": hashlib.sha256(readers_entry.read_bytes()).hexdigest(),
                },
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
