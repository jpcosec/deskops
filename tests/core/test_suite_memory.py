from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from deskops.core import atoms as atoms_service
from deskops.core import closure as closure_service
from deskops.core import doc_access
from tests import conftest


def test_clear_global_caches_now_empties_every_per_store_cache() -> None:
    """A cache keyed by a test's throwaway store that the autouse cleanup misses
    keeps that store's payloads alive for the whole worker (the -n 4 RSS leak)."""
    doc_access._DOC_PAYLOADS[("/tmp/x", object)] = ("x", {})
    doc_access._READ_HASHES["/tmp/x"] = None
    doc_access._INDEX_ENTRIES["/tmp/x"] = ("sig", {})
    doc_access._MODEL_BASES["/tmp/x"] = ("sig", {})
    doc_access._INDEXED_PAYLOADS[("/tmp/x", "sig", "M", "n")] = {}
    closure_service._TARGET_IDENTITIES["/tmp/x"] = ((0, 0, 0), "")
    atoms_service._ATOM_STEMS["/tmp/x"] = (object(), frozenset())

    conftest._clear_global_caches_now()

    assert doc_access._DOC_PAYLOADS == {}
    assert doc_access._READ_HASHES == {}
    assert doc_access._INDEX_ENTRIES == {}
    assert doc_access._MODEL_BASES == {}
    assert doc_access._INDEXED_PAYLOADS == {}
    assert closure_service._TARGET_IDENTITIES == {}
    assert atoms_service._ATOM_STEMS == {}


def test_rss_mb_reports_this_process() -> None:
    assert conftest._rss_mb() > 0


def test_pyproject_declares_the_suite_worker_rule() -> None:
    """The machine/workers rule lives in the suite config, machine-independent:
    machine-specific hosts/paths go to desk/config.local.json, not versioned files."""
    text = (Path(__file__).resolve().parents[2] / "pyproject.toml").read_text(encoding="utf-8")
    assert "-n 4" in text
    assert "queue_min_available_gb" in text
    assert "config.local.json" in text
