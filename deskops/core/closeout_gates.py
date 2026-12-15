"""Closeout evidence gates.

Closeout verification accepts only real evidence: a lowercase commit id naming
a commit in HEAD's history, and a test file of the repository's toolchain
inside the repository (``tests/`` by default; Clojure tests under ``test/`` and
the patterns a desk declares in ``closeout_test_patterns`` count too). A
front-matter string that merely looks like evidence is not evidence.
"""

from __future__ import annotations

import fnmatch
import re
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from deskops.core.effects import GitRefChecker
    from deskops.core.identity import RegisteredRepository


COMMIT_ID_PATTERN = re.compile(r"[0-9a-f]{7,40}")
#: A prefix that can name a repository of the ecosystem registry: no path separator, no space.
REPO_ID_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
URL_PATTERN = re.compile(r"https?://\S+")

# Closed vocabulary for a task's declared closeout evidence. `atom` and
# `materialization` are alternatives of one gate: either link satisfies it.
CLOSEOUT_EVIDENCE_VOCABULARY = ("tests", "commit", "atom", "materialization", "document", "external")

CODE_EVIDENCE = ("tests", "commit", "atom", "materialization")
DOCUMENT_EVIDENCE = ("commit", "document")
EXTERNAL_EVIDENCE = ("external",)

DOCUMENT_SUFFIXES = frozenset({".md", ".rst", ".txt", ".adoc", ".yaml", ".yml"})


class CloseoutEvidenceError(ValueError):
    """The declared closeout evidence is invalid or missing."""


def normalize_declared_evidence(value: Any) -> list[str]:
    """Validate a declared evidence list against the closed vocabulary, keeping order."""
    if value in (None, ""):
        return []
    items = value if isinstance(value, (list, tuple)) else [value]
    declared: list[str] = []
    for item in items:
        kind = str(item).strip().lower()
        if not kind:
            continue
        if kind not in CLOSEOUT_EVIDENCE_VOCABULARY:
            raise CloseoutEvidenceError(
                f"Unknown closeout evidence '{item}'. Allowed: {', '.join(CLOSEOUT_EVIDENCE_VOCABULARY)}."
            )
        if kind not in declared:
            declared.append(kind)
    return declared


def order_evidence_kinds(kinds: list[str]) -> list[str]:
    """Deduplicate a declared evidence list in the vocabulary order, keeping the kinds that
    are declared on a type but not in the CLI vocabulary (``children``, ``goldens``) last.
    """
    seen: list[str] = []
    for kind in [*CLOSEOUT_EVIDENCE_VOCABULARY, *kinds]:
        if kind in kinds and kind not in seen:
            seen.append(kind)
    return seen


def collapse_link_kinds(kinds: list[str]) -> list[str]:
    """Show atom and materialization as the one alternative gate they are."""
    if "atom" in kinds and "materialization" in kinds:
        out: list[str] = []
        for kind in kinds:
            label = "atom|materialization" if kind in {"atom", "materialization"} else kind
            if label not in out:
                out.append(label)
        return out
    return list(kinds)


def gate_summary(declared: list[str], found: list[str]) -> str:
    declared_text = ", ".join(collapse_link_kinds(declared)) or "nada"
    found_text = ", ".join(found) or "nada"
    return f"esta tarea declaró {declared_text}; encontré {found_text}"


TEST_FILE_SUFFIXES = (
    ".py",
    ".test.ts",
    ".test.tsx",
    ".test.jsx",
    ".spec.ts",
    ".spec.tsx",
    ".spec.jsx",
    ".test.mjs",
    ".test.js",
    ".test.cjs",
    ".spec.mjs",
    ".spec.js",
    ".spec.cjs",
)

#: Clojure/ClojureScript test files (``*_test.clj[cs]``), the native tests of a
#: ``test/`` tree such as kimun's ``test/kimun/**/*_test.cljc`` (run with ``bb test``).
CLOJURE_TEST_SUFFIXES = ("_test.clj", "_test.cljc", "_test.cljs")


def _has_test_suffix_hint(text: str) -> bool:
    path_text = text.split("::", 1)[0]
    return ".py" in text or path_text.endswith(TEST_FILE_SUFFIXES) or path_text.endswith(CLOJURE_TEST_SUFFIXES)


def _normalize_test_pattern(pattern: Any) -> str | None:
    """A desk-declared test glob as a repo-relative POSIX pattern, or ``None`` when it cannot
    name a file inside the repository (empty, absolute, or escaping through ``..``)."""
    text = str(pattern or "").strip().replace("\\", "/")
    while text.startswith("./"):
        text = text[2:]
    if not text or text.startswith("/") or ".." in Path(text).parts:
        return None
    return text


def _as_list(value: Any) -> list[Any]:
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def _append_atoms_evidence(payload: dict[str, Any], evidence: dict[str, list[str]]) -> None:
    # The task's typed `atoms` field (AtomDoc ids) is atom evidence like an atom
    # reference: every value counts, with no prefix filter.
    for atom in _as_list(payload.get("atoms")):
        atom_id = str(atom).strip()
        if atom_id and atom_id not in evidence["atom"]:
            evidence["atom"].append(atom_id)


def _has_excluded_test_dir(directories: Any) -> bool:
    return any(part.startswith(".") or part in {"site-packages", "node_modules"} for part in directories)


def _is_test_location(service: Any, resolved: Path, directories: Any, files: Any) -> bool:
    if "tests" in directories:
        return True
    if "test" in directories and resolved.name.endswith(CLOJURE_TEST_SUFFIXES):
        return True
    return _declared_in_files(service.root, resolved, files)


def _declared_in_files(root: Path, resolved: Path, files: Any) -> bool:
    for entry in files or []:
        declared = str(entry).strip()
        if declared and not Path(declared).is_absolute() and (root / declared).resolve() == resolved:
            return True
    return False


class CloseoutGatesService:
    def __init__(self, root: Path, test_patterns: Any = None, git_refs: GitRefChecker | None = None) -> None:
        self.root = root.resolve()
        self._git_refs = git_refs
        if test_patterns is None:
            test_patterns = self._configured_test_patterns()
        patterns = (test_patterns,) if isinstance(test_patterns, str) else (test_patterns or [])
        self.test_patterns: tuple[str, ...] = tuple(
            normalized for pattern in patterns if (normalized := _normalize_test_pattern(pattern)) is not None
        )

    def _configured_test_patterns(self) -> list[str]:
        """The ``closeout_test_patterns`` of the desk at ``<root>/desk/config.json``, if readable."""
        try:
            from deskops.core.config import DeskConfig

            return list(DeskConfig.load(self.root / "desk").closeout_test_patterns)
        except Exception:  # noqa: BLE001 - an unreadable desk config widens nothing; the built-in suffixes stand
            return []

    def _matches_test_pattern(self, relative_path: str) -> bool:
        """True when a repo-relative path matches a desk-declared ``closeout_test_patterns`` glob."""
        return any(fnmatch.fnmatchcase(relative_path, pattern) for pattern in self.test_patterns)

    def _has_test_hint(self, text: str) -> bool:
        if _has_test_suffix_hint(text):
            return True
        path_text = text.split("::", 1)[0].strip().strip("\"'")
        while path_text.startswith("./"):
            path_text = path_text[2:]
        return bool(path_text) and not Path(path_text).is_absolute() and self._matches_test_pattern(path_text)

    def closeout_reference_evidence(
        self,
        payload: dict[str, Any],
        *,
        points_to_atom: Callable[[str], bool],
        points_to_routed_follow_up: Callable[[str], bool],
        points_to_commit: Callable[[str], bool] | None = None,
    ) -> dict[str, list[str]]:
        """Classify the task's references by evidence kind.

        ``points_to_commit`` replaces the local commit check, so a caller can count a
        ``<repo-id>:<sha>`` reference resolved in another registered repository.
        """
        points_to_commit = points_to_commit or self.reference_points_to_commit
        evidence = {"tests": [], "atom": [], "commit": [], "follow_up": [], "document": [], "external": []}
        references = _as_list(payload.get("references"))
        files = _as_list(payload.get("files"))
        for reference in references:
            self._classify_reference(
                reference, files, evidence, points_to_atom, points_to_routed_follow_up, points_to_commit
            )
        _append_atoms_evidence(payload, evidence)
        for candidate in [*references, *files]:
            ref = str(candidate).strip()
            if ref and self.reference_points_to_document(ref) and ref not in evidence["document"]:
                evidence["document"].append(ref)
        return evidence

    def _classify_reference(
        self, reference, files, evidence, points_to_atom, points_to_routed_follow_up, points_to_commit
    ) -> None:
        ref = str(reference).strip()
        if not ref:
            return
        if self.reference_points_to_test(ref, files=files):
            evidence["tests"].append(ref)
        if points_to_atom(ref):
            evidence["atom"].append(ref)
        if points_to_commit(ref):
            evidence["commit"].append(ref)
        if points_to_routed_follow_up(ref):
            evidence["follow_up"].append(ref)
        if self.reference_points_to_url(ref):
            evidence["external"].append(ref)

    @staticmethod
    def reference_points_to_url(reference: str) -> bool:
        """True for an http(s) URL: the record of work done outside this repository."""
        return bool(URL_PATTERN.fullmatch(reference.strip()))

    def reference_points_to_document(self, reference: str) -> bool:
        """True only for an existing document file inside the repository.

        Documents are prose or spec files (``DOCUMENT_SUFFIXES``). Test sources and
        the task bundle itself, which closure removes, are not documents.
        """
        path = Path(reference.split("::", 1)[0].strip())
        if not str(path) or path.is_absolute():
            return False
        resolved = (self.root / path).resolve()
        if resolved.suffix.lower() not in DOCUMENT_SUFFIXES or not resolved.is_file():
            return False
        if not resolved.is_relative_to(self.root):
            return False
        excluded = ((self.root / "tests").resolve(), (self.root / "desk" / "tasks").resolve())
        return not any(resolved.is_relative_to(parent) for parent in excluded)

    def reference_points_to_test(self, reference: str, files: list[Any] | None = None) -> bool:
        """True only for an existing test file inside the repository that is a test location.

        A test file is a ``.py`` file, a TypeScript test (``.test.ts``, ``.test.tsx``,
        ``.test.jsx``, ``.spec.ts``, ``.spec.tsx``, ``.spec.jsx``), a node test
        (``.test.mjs``, ``.test.js``, ``.test.cjs``, ``.spec.mjs``, ``.spec.js``,
        ``.spec.cjs``), a Clojure test (``*_test.clj``, ``*_test.cljc``, ``*_test.cljs``)
        or a file matching a pattern the desk declares in ``closeout_test_patterns``
        (``desk/config.json``), the way a repository declares the tests of its own
        toolchain (p. ej. ``test/**/*_test.cljc``).

        After dropping an optional ``::node`` suffix (the node is not validated) and the
        ``pytest <path>`` form (a command form such as ``bb test <path>`` cites its path
        the same way), the reference must name an existing file, relative to the root,
        which resolves inside the root. A built-in test file counts when one of its
        directories (relative to the root) is named ``tests`` (``tests/``,
        ``runtime/foo/tests/``, ``ops/tests/sub/``), when it is a Clojure test under a
        directory named ``test``, when its path matches a declared pattern, or when its
        path is declared in ``files``, the evaluated TaskDoc's ``files``: they widen where
        tests may live but are not evidence by themselves. Absolute paths, paths that
        leave the root through ``..`` or a symlink, and files under a directory starting
        with ``.`` or named ``site-packages`` or ``node_modules`` (third-party code) are
        not evidence, even for a declared pattern. Each reference is checked on its own;
        the disk is not walked.
        """
        return any(
            self._test_candidate_matches(candidate, files) for candidate in self._test_path_candidates(reference)
        )

    def _test_candidate_matches(self, candidate: str, files: list[Any] | None) -> bool:
        path_text = candidate.split("::", 1)[0]
        path = Path(path_text)
        if not path_text or path.is_absolute():
            return False
        resolved = (self.root / path).resolve()
        if not resolved.is_file() or not resolved.is_relative_to(self.root):
            return False
        relative = resolved.relative_to(self.root)
        directories = relative.parts[:-1]
        if _has_excluded_test_dir(directories):
            return False
        if self._matches_test_pattern(relative.as_posix()):
            return True
        if not self._is_test_suffix(resolved.name):
            return False
        return _is_test_location(self, resolved, directories, files)


    def _checker(self) -> GitRefChecker:
        """The injected git adapter; core never runs git itself (layer R1)."""
        if self._git_refs is None:
            raise RuntimeError(
                "CloseoutGatesService needs a GitRefChecker (from deskops.runtime.git_refs, "
                "injected by deskops.operations) to resolve commit references."
            )
        return self._git_refs

    def full_commit_sha(self, reference: str) -> str:
        """The full id of a commit reference that passes ``reference_points_to_commit``, else ''."""
        if not self.reference_points_to_commit(reference):
            return ""
        return self._checker().resolve_commit(self.root, reference.strip())

    def reference_points_to_commit(self, reference: str) -> bool:
        """True only for a lowercase hex id resolving to HEAD or an ancestor.

        The pattern rejects symbolic names such as ``HEAD`` or ``main``; an
        ambiguous abbreviation does not resolve; an unrelated or
        descendant commit fails the ancestor check.
        """
        candidate = reference.strip()
        if not COMMIT_ID_PATTERN.fullmatch(candidate):
            return False
        checker = self._checker()
        full_sha = checker.resolve_commit(self.root, candidate)
        if not full_sha:
            return False
        return checker.is_ancestor(self.root, full_sha, "HEAD")

    def build_closeout_graph_context(self) -> CloseoutGraph:
        """The declared-edge graph the closeout link gate reads, built lazily.

        Nodes come from one pass over the repository's document surfaces and file tree,
        tracked documents and schema edges from one read of the sldb index; the declared
        edges of a document are read only when the gate asks about it.
        """
        from deskops.core.project_graph import desk_graph

        return CloseoutGraph(desk_graph(self.root))

    @staticmethod
    def _is_test_suffix(name: str) -> bool:
        return name.endswith(TEST_FILE_SUFFIXES) or name.endswith(CLOJURE_TEST_SUFFIXES)

    def _test_path_candidates(self, reference: str) -> list[str]:
        candidates: list[str] = []
        stripped = reference.strip()
        if stripped.startswith("pytest "):
            for token in stripped.split()[1:]:
                token = token.strip("\"'")
                if token.startswith("-"):
                    continue
                if self._has_test_hint(token):
                    candidates.append(token)
        elif " " in stripped:
            # A command form of another toolchain (``bb test <path>``, ``go test <path>``)
            # cites its test path token by token, like the ``pytest <path>`` form.
            for token in stripped.split():
                token = token.strip("\"'")
                if token.startswith("-"):
                    continue
                if self._has_test_hint(token):
                    candidates.append(token)
        elif self._has_test_hint(stripped):
            candidates.append(stripped)
        return candidates


class RepositoryReferences:
    """Split closeout references qualified by a registered repository: ``<repo-id>:<value>``.

    The reference is cut at its first ``:``. When what comes before it is the id of a
    repository in the desk's own registry (``desk/registry/repo-*.md``), the rest is the
    value (a commit id or a test path, which may carry a pytest ``::node``) and it is
    checked in that repository's root. Otherwise the whole reference is what it was
    before: a local commit, a local test path or an http(s) URL. A prefix naming the desk
    itself (its ``project_identity`` or a registered repository whose root is the desk's
    root) is local: the value is checked as an unqualified reference.

    Commit evidence (``split(..., ecosystem=True)``, ``points_to_commit``) also resolves a
    prefix the desk's registry does not list in the ecosystem registry, the one
    ``deskops message send --to`` falls back to; the desk's own registry wins when both list
    it. An ecosystem registry that cannot be read or names an id twice resolves nothing.
    """

    def __init__(
        self,
        root: Path,
        entries: list[RegisteredRepository],
        *,
        own_identity: str | None = None,
        ecosystem: Callable[[], list[RegisteredRepository]] | None = None,
        git_refs: GitRefChecker | None = None,
    ) -> None:
        self.root = root.resolve()
        self.entries = {entry.id: entry for entry in entries}
        self.own_identity = (own_identity or "").strip() or None
        self._ecosystem_loader = ecosystem
        self._ecosystem_entries: dict[str, RegisteredRepository] | None = None
        self._gates: dict[Path, CloseoutGatesService] = {}
        self._git_refs = git_refs

    def split(self, reference: str, *, ecosystem: bool = False) -> tuple[RegisteredRepository | None, str]:
        """(the other repository, the value) for a qualified reference, else (None, the local reference).

        With ``ecosystem`` a prefix missing from the desk's registry is looked up in the
        ecosystem registry too.
        """
        text = reference.strip()
        if CloseoutGatesService.reference_points_to_url(text) or ":" not in text:
            return None, text
        prefix, value = text.split(":", 1)
        if self.own_identity is not None and prefix == self.own_identity:
            return None, value.strip()
        entry = self.entries.get(prefix)
        if entry is None and ecosystem:
            entry = self._ecosystem_entry(prefix)
        if entry is None:
            return None, text
        if entry.repo_root is not None and entry.repo_root.resolve() == self.root:
            return None, value.strip()
        return entry, value.strip()

    def _ecosystem_entry(self, repo_id: str) -> RegisteredRepository | None:
        if self._ecosystem_loader is None or not REPO_ID_PATTERN.fullmatch(repo_id):
            return None
        if self._ecosystem_entries is None:
            try:
                loaded = self._ecosystem_loader()
            except Exception:  # noqa: BLE001 - an unreadable or ambiguous registry resolves nothing
                loaded = []
            self._ecosystem_entries = {entry.id: entry for entry in loaded}
        return self._ecosystem_entries.get(repo_id)

    def points_to_commit(self, reference: str, local: CloseoutGatesService) -> bool:
        """True for a commit ``reference_points_to_commit`` accepts, in its repository.

        A ``<repo-id>:<sha>`` whose repository resolves (desk registry, then ecosystem
        registry) is checked in that repository's root; one whose root is missing on this
        machine does not count. Anything else is checked by ``local``.
        """
        entry, value = self.split(reference, ecosystem=True)
        if entry is None:
            return local.reference_points_to_commit(value)
        if self.missing_root_message(entry) is not None:
            return False
        return self.gates(entry).reference_points_to_commit(value)

    def full_commit_sha(self, reference: str, local: CloseoutGatesService) -> str:
        """The full id of a commit ``points_to_commit`` accepts, ``<repo-id>:<sha>`` for another repo; else ''."""
        entry, value = self.split(reference, ecosystem=True)
        if entry is None:
            return local.full_commit_sha(value)
        if self.missing_root_message(entry) is not None:
            return ""
        sha = self.gates(entry).full_commit_sha(value)
        return f"{entry.id}:{sha}" if sha else ""

    def missing_commit_roots(self, references: list[str]) -> list[str]:
        """The refusals of commit-shaped ``<repo-id>:<sha>`` references whose repository is not on this machine."""
        messages: list[str] = []
        for reference in references:
            entry, value = self.split(reference, ecosystem=True)
            if entry is None or not COMMIT_ID_PATTERN.fullmatch(value):
                continue
            message = self.missing_root_message(entry)
            if message is not None and message not in messages:
                messages.append(message)
        return messages

    @staticmethod
    def missing_root_message(entry: RegisteredRepository) -> str | None:
        """The refusal for a registered repository whose root is not on this machine, else None."""
        if entry.repo_root is not None and entry.repo_root.is_dir():
            return None
        location = entry.repo_root if entry.repo_root is not None else entry.relative_path or "(no path)"
        return f"Registered repository {entry.id} is not at {location} on this machine."

    def gates(self, entry: RegisteredRepository) -> CloseoutGatesService:
        """The evidence gates of a registered repository, rooted at its registered root."""
        assert entry.repo_root is not None
        root = entry.repo_root.resolve()
        if root not in self._gates:
            self._gates[root] = CloseoutGatesService(root, git_refs=self._git_refs)
        return self._gates[root]


class CloseoutGraph:
    """What the closeout link gate asks of the declared-edge graph.

    The gate needs, for a changed file, the edges leaving its node and the edges a
    materialization points at it, plus the edges that link test files to atoms or
    materializations. Only the materialization documents and the documents the gate asks
    about are read; ``edges_around`` and ``test_link_edges`` return supersets of what the
    gate keeps, in the order a full scan of the sorted edge list would visit them, so the
    gate's own conditions produce the same evidence in the same order.
    """

    def __init__(self, graph: Any) -> None:
        self.graph = graph
        lookup = graph.nodes.lookup
        self.node_ids_by_path = {path: node.id for path, node in lookup.by_path.items()}
        materializations = sorted(
            node_id for node_id in lookup.existing_ids | graph.node_ids() if node_id.startswith("materialization:")
        )
        self.invalid_materializations = {node_id for node_id in materializations if graph.missing_from(node_id)}
        self._materialization_edges_to: dict[str, list[Any]] = {}
        for node_id in materializations:
            for edge in graph.edges_from(node_id):
                self._materialization_edges_to.setdefault(edge.target_id, []).append(edge)

    def node_id(self, relative_path: str) -> str | None:
        return self.node_ids_by_path.get(relative_path)

    def edges_around(self, node_id: str) -> list[Any]:
        """Edges leaving ``node_id`` and materialization edges into it, sorted and unique."""
        return _sorted_unique([*self.graph.edges_from(node_id), *self._materialization_edges_to.get(node_id, [])])

    def test_link_edges(self) -> list[Any]:
        """Edges leaving a test file, and materialization edges into a test file."""
        edges = [
            edge
            for node_id in sorted(self.graph.node_ids())
            if node_id.startswith("test_file:")
            for edge in self.graph.edges_from(node_id)
        ]
        edges += [
            edge
            for target_id, into in self._materialization_edges_to.items()
            if target_id.startswith("test_file:")
            for edge in into
        ]
        return _sorted_unique(edges)


def _sorted_unique(edges: list[Any]) -> list[Any]:
    unique = {(edge.source_id, edge.target_id, edge.role, edge.provenance_locator): edge for edge in edges}
    return [unique[key] for key in sorted(unique)]
