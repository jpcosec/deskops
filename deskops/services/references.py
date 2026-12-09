"""Incoming references of a desk document: ``sldb.api.referrers`` and ``rewrite_references`` (GD22).

The desk's graph is the one its ``store.yaml`` declares (``deskops.graph.desk_graph``) and is
passed to both. sldb finds the declared fields in the store's edge index and the prose mentions
with the graph's ``MentionPattern`` rules; it drops a mention on a frontmatter line that repeats
a field, rewrites fields and mentions, and leaves the excluded documents alone. This module only
names a desk path the way sldb does (a tracked document by its path, an untracked file by its
graph node id) and locates each reference as ``<path> (<field>)`` or ``<path>:<line>``.

Every write joins the caller's ``desk_transaction``, so a failure restores every file. A desk
without a store yet (``desk install`` before ``init``) has no fields: its mentions come from the
graph (``mention_hits``) and are rewritten line by line (``rewritten_line``) into plain files,
because ``referrers`` and ``rewrite_references`` need a store.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
import sys
from typing import TYPE_CHECKING
from typing import Any

from deskops import doc_access
from deskops.graph.desk_graph import desk_graph
from deskops.graph.desk_graph import desk_graph_config
from deskops.paths import package_pythonpath

if TYPE_CHECKING:
    from sldb.api import Referrer
    from sldb.api.documents.transaction import Transaction


@dataclass(frozen=True)
class Inbound:
    """One incoming reference: the file that holds it and where it sits in that file."""

    path: str
    location: str
    referrer: Referrer


class _Desk:
    """The desk's store, its graph and its tracked paths, read once per call."""

    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        self.store = doc_access.store_path(self.root) if doc_access.has_store(self.root) else None
        self.graph: Any = desk_graph(self.root)
        self.paths = {f"{entry.model}:{entry.name}": path for path, entry in doc_access.index_entries(self.root).items()} if self.store else {}
        self.tracked = set(self.paths.values())

    def relative(self, path: Path | str) -> str:
        return doc_access.relative_path(self.root, path)

    def name(self, path: Path | str) -> str | None:
        """What sldb resolves for ``path``: its tracked path, else its graph node id; None when it is neither."""
        relative = self.relative(path)
        if relative in self.tracked:
            return relative
        node = self.graph.nodes.lookup.by_path.get(relative)
        return node.id if node is not None else None

    def mentions(self, node_id: str) -> list[Referrer]:
        """The prose mentions of ``node_id`` the graph captures (a desk without a store)."""
        from sldb.api.edges.rewrite_mentions import mention_hits

        return [referrer for referrer, _ in mention_hits(self.graph, node_id)]

    def rewrite_mentions(self, path: Path | str, replacement: Path | str, skipped: set[str]) -> list[str]:
        """Rewrite the mentions of ``path`` to name ``replacement`` in plain files (a desk without a store)."""
        from sldb.api.edges.referrers import Target
        from sldb.api.edges.rewrite_mentions import rewritten_line

        old, new = (Target(self.relative(item), None, None, None, self.name(item)) for item in (path, replacement))
        by_file: dict[str, list[Referrer]] = {}
        for referrer in self.mentions(str(old.node_id)):
            if referrer.source not in skipped:
                by_file.setdefault(referrer.source, []).append(referrer)
        changed: list[str] = []
        for relative, found in by_file.items():
            file = self.root / relative
            text = file.read_text(encoding="utf-8")
            lines = text.split("\n")
            for referrer in found:
                number = int(str(referrer.location).rsplit(":", 1)[1])
                lines[number - 1], made, _ = rewritten_line(lines[number - 1], self.graph, old, new, referrer)
                if made:
                    changed.append(str(referrer.location))
            if "\n".join(lines) != text:
                file.write_text("\n".join(lines), encoding="utf-8")
        return changed

    def inbound(self, referrer: Referrer) -> Inbound:
        if referrer.origin == "schema":
            source = self.paths.get(referrer.source, referrer.source)
            return Inbound(path=source, location=f"{source} ({referrer.field})", referrer=referrer)
        return Inbound(path=referrer.source, location=referrer.location or referrer.source, referrer=referrer)


def referrers_of(root: Path, path: Path | str, *, excluded: Iterable[Path | str] = ()) -> list[Inbound]:
    """Every reference to the document at ``path``. Files in ``excluded`` are left out, and so is the document itself.

    A field reference is located at ``<path> (<field>)``, a mention at ``<path>:<line>``.
    """
    from sldb.api import referrers

    desk = _Desk(root)
    target = desk.name(path)
    if target is None:
        return []
    skipped = {desk.relative(item) for item in (path, *excluded)}
    found = referrers(desk.store, target, graph=desk.graph) if desk.store is not None else desk.mentions(target)
    return [item for item in map(desk.inbound, found) if item.path not in skipped]


def rewrite_referrers(
    root: Path,
    path: Path | str,
    replacement: Path | str | None,
    *,
    transaction: Transaction | None,
    excluded: Iterable[Path | str] = (),
) -> list[str]:
    """Point every reference to ``path`` at ``replacement``. With None, remove the field references.

    Mentions in prose are never deleted, so with None they are left in place. Every write
    joins ``transaction``. Returns where each change was made: ``<path> (<field>)`` or
    ``<path>:<line>``.
    """
    from sldb.api import rewrite_references

    desk = _Desk(root)
    target = desk.name(path)
    if target is None:
        return []
    new = desk.name(replacement) if replacement is not None else None
    if replacement is not None and new is None:
        raise ValueError(f"{desk.relative(replacement)} is neither a tracked document nor a desk graph node")
    if desk.store is None:
        return desk.rewrite_mentions(path, replacement, {desk.relative(item) for item in (path, *excluded)}) if replacement is not None else []
    excluded_sources = [name for name in (desk.relative(item) for item in (path, *excluded)) if name in desk.tracked]
    report = rewrite_references(
        desk.store,
        target,
        new,
        transaction=transaction,
        pythonpath=package_pythonpath(),
        graph=desk.graph,
        excluded_sources=excluded_sources,
    )
    changed = [
        f"{desk.paths.get(change['source'], change['source'])} ({change['field']})" if change.get("field") else str(change.get("location") or change["source"])
        for change in report.changed
    ]
    doc_access.forget_index(desk.root)
    return list(dict.fromkeys(changed))


def dangling_referrers(root: Path, path: Path | str, *, excluded: Iterable[Path | str] = ()) -> list[Inbound]:
    """The references a deletion of ``path`` would leave behind.

    Provenance fields (``from_drawer``) are left out: once the source is deleted they are
    records, not references.
    """
    return [item for item in referrers_of(root, path, excluded=excluded) if item.referrer.field not in desk_graph_config().provenance_fields]


def alert_dangling(removed: str, inbound: Iterable[Inbound]) -> None:
    """Print one ``alert:`` line to stderr for each file that still references the removed document. The exit code does not change."""
    for path in dict.fromkeys(item.path for item in inbound):
        print(f"alert: {removed} still referenced by {path}", file=sys.stderr)
