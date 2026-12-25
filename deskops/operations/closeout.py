"""R4 closeout operations: verify, commit, supersede, resolved-by, retire, defer."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml
from sldb.api import build_store, render_payload, take_transition

from ..documents import address, create, model_type, read
from .interface import OperationError, _finding_text, _operation, _store, _task_row

_URL = re.compile(r"^https?://\S+$")
_COMMIT = re.compile(r"^[0-9a-f]{7,40}$")

_FLOOR = {
    "task.code": ["tests", "commit", "atom", "materialization"],
    "task.docs": ["commit", "document"],
    "task.debug": ["tests", "commit", "atom", "materialization"],
    "task.refactor": ["tests", "commit", "atom", "materialization"],
    "task.decision": ["commit", "document"],
    "task.aggregate": ["commit"],
    "task.external": ["external"],
}
_ORDER = ["tests", "commit", "atom", "materialization", "document", "external"]


def _now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat()


def _git(root: Path, *argv: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", *argv], cwd=root, capture_output=True, text=True)


def _in_head(root: Path, rel: str) -> bool:
    return _git(root, "cat-file", "-e", f"HEAD:{rel}").returncode == 0


def _staged_under(root: Path, rel: str) -> bool:
    result = _git(root, "diff", "--cached", "--name-only", "--", rel)
    return result.returncode == 0 and bool(result.stdout.strip())


_REPO_COMMIT = re.compile(r"^(?P<repo>[A-Za-z0-9][\w.-]*):(?P<sha>[0-9a-f]{7,40})$")


def _registered_repo_root(root: Path, name: str) -> Path | None:
    """The checkout of a repo named in this desk's registry (``repo-<name>`` or ``<name>``)."""
    from ._comun import _registry_entries

    wanted = {name, name.removeprefix("repo-"), f"repo-{name.removeprefix('repo-')}"}
    for entry in _registry_entries(root / "desk", root):
        if entry["id"] in wanted and entry["root"] is not None:
            return Path(entry["root"])
    return None


def _is_ancestor(root: Path, ref: str) -> bool:
    """A commit of this repo reachable from HEAD, or ``<repo>:<sha>`` reachable from the HEAD of a
    repo in this desk's registry (work whose code lives in another repo)."""
    text = ref.strip()
    if _COMMIT.fullmatch(text):
        return _git(root, "merge-base", "--is-ancestor", text, "HEAD").returncode == 0
    match = _REPO_COMMIT.fullmatch(text)
    if not match:
        return False
    other = _registered_repo_root(root, match["repo"])
    if other is None or not (other / ".git").exists():
        return False
    return _git(other, "merge-base", "--is-ancestor", match["sha"], "HEAD").returncode == 0


def _ref_resolves(root: Path, ref: str) -> bool:
    text = ref.strip()
    if not text:
        return False
    if (root / text).exists():
        return True
    if _is_ancestor(root, text):
        return True
    if _URL.fullmatch(text):
        return True
    return False


def _rebuild(root: Path) -> None:
    try:
        build_store(root / ".sldb", apply=True, pythonpath=str(root))
    except Exception:  # noqa: BLE001 - the files are the truth; a stale index is rebuilt next time
        pass


def _declared_floor(task_type: str) -> list[str]:
    return list(_FLOOR.get(task_type or "task.code", _FLOOR["task.code"]))


def _order_kinds(kinds: list[str]) -> list[str]:
    seen: list[str] = []
    for kind in [*_ORDER, *kinds]:
        if kind in kinds and kind not in seen:
            seen.append(kind)
    return seen


@dataclass(frozen=True)
class _EvidenceScan:
    """Everything one evidence finder may look at: the repo, the task payload and its refs."""

    root: Path
    refs: list[str]
    both: list[str]
    payload: dict[str, Any]


_TEST_SUFFIXES = ("_test.py", ".test.ts", ".test.jsx", ".spec.ts", ".test.js")


def _as_repo_path(root: Path, ref: str) -> Path:
    path = Path(ref)
    return path if path.is_absolute() else root / path


def _looks_like_test(ref: str, name: str) -> bool:
    path = f"/{ref.lstrip('./')}"
    return "/tests/" in path or "/test/" in path or name.startswith("test_") or name.endswith(_TEST_SUFFIXES)


_REPO_PATH = re.compile(r"^(?P<repo>[A-Za-z][\w.-]*):(?P<path>[^/:][^:]*)$")


def _is_test_file(root: Path, ref: str) -> bool:
    """A test file of this repo, or ``<repo>:<path>`` naming a test file in a repo of this desk's
    registry (a capability proven by a test that lives elsewhere)."""
    match = _REPO_PATH.fullmatch(ref.strip())
    if match and not _COMMIT.fullmatch(match["path"]):
        other = _registered_repo_root(root, match["repo"])
        path = other / match["path"] if other is not None else None
        return path is not None and path.is_file() and _looks_like_test(match["path"], path.name)
    path = _as_repo_path(root, ref)
    return path.is_file() and _looks_like_test(ref, path.name)


def _is_atom_ref(root: Path, ref: str) -> bool:
    return (root / ref).is_file() and "desk/atoms/" in ref


def _is_materialization_ref(root: Path, ref: str) -> bool:
    return (root / ref).is_file() and "desk/atoms/" not in ref and "desk/materializations/" in ref


def _tests_from_validation(scan: _EvidenceScan) -> list[str]:
    for item in scan.payload.get("validation") or []:
        for token in str(item).replace("=", " ").split():
            if (scan.root / token).is_file() and (
                token.startswith(("tests/", "test/")) or Path(token).name.startswith("test_")
            ):
                return [token]
    return []


def _found_commits(scan: _EvidenceScan) -> list[str]:
    return [ref for ref in scan.refs if _is_ancestor(scan.root, ref)]


def _is_self_ref(scan: _EvidenceScan, ref: str) -> bool:
    """N11: the task's own file and its review receipts are not evidence of the task."""
    task_id = str(scan.payload.get("id") or "")
    text = ref.strip().lstrip("./")
    return bool(task_id) and (text == f"desk/tasks/{task_id}.md" or text.startswith(f"desk/reviews/{task_id}/"))


def _found_documents(scan: _EvidenceScan) -> list[str]:
    return [
        ref
        for ref in scan.both
        if not _URL.fullmatch(ref)
        and not _COMMIT.fullmatch(ref)
        and not _is_self_ref(scan, ref)
        and _as_repo_path(scan.root, ref).is_file()
    ]


def _found_externals(scan: _EvidenceScan) -> list[str]:
    return [ref for ref in scan.refs if _URL.fullmatch(ref)]


def _found_tests(scan: _EvidenceScan) -> list[str]:
    named = [ref for ref in scan.both if _is_test_file(scan.root, ref)]
    return named or _tests_from_validation(scan)


def _found_atoms(scan: _EvidenceScan) -> list[str]:
    named = [str(item) for item in (scan.payload.get("atoms") or [])]
    return [*named, *(ref for ref in scan.both if _is_atom_ref(scan.root, ref))]


def _found_materializations(scan: _EvidenceScan) -> list[str]:
    return [ref for ref in scan.both if _is_materialization_ref(scan.root, ref)]


_EVIDENCE_FINDERS: dict[str, Callable[[_EvidenceScan], list[str]]] = {
    "commit": _found_commits,
    "document": _found_documents,
    "external": _found_externals,
    "tests": _found_tests,
    "atom": _found_atoms,
    "materialization": _found_materializations,
}


def _scan_evidence(root: Path, payload: dict[str, Any]) -> _EvidenceScan:
    refs = [str(item) for item in (payload.get("references") or [])]
    files = [str(item) for item in (payload.get("files") or [])]
    return _EvidenceScan(root=root, refs=refs, both=[item for item in [*refs, *files] if item], payload=payload)


def _evidence_found(root: Path, payload: dict[str, Any], declared: list[str]) -> dict[str, list[str]]:
    """The declared evidence kinds with what the repo holds for each (unknown kinds stay empty)."""
    scan = _scan_evidence(root, payload)
    return {kind: _EVIDENCE_FINDERS[kind](scan) if kind in _EVIDENCE_FINDERS else [] for kind in declared}


def _evidence_receipt(
    root: Path,
    *,
    row: dict[str, str],
    task_id: str,
    kind: str,
    items: list[str],
    accepted: bool,
) -> None:
    review_dir = root / "desk" / "reviews" / task_id
    n = len(list(review_dir.glob(f"evidence-{kind}-*.md"))) + 1 if review_dir.is_dir() else 1
    review_id = f"review-{task_id}-evidence-{kind}-{n}"
    now = _now()
    verdict = "accepted" if accepted else "rejected"
    reason = "verified" if accepted else "not found"
    payload: dict[str, Any] = {
        "id": review_id,
        "title": f"Closeout evidence {kind} of {task_id}",
        "kind": "evidence",
        "fact": kind,
        "value": "\n".join(items),
        "subject": "doc:" + address(row["model"], task_id),
        "subject_ref": "",
        "engine": "deskops-closeout",
        "actor": "deskops",
        "run_dir": "",
        "input_sha256": "",
        "contract_sha256": "",
        "output_sha256": "",
        "verdict": verdict,
        "reason": reason,
        "created_at": now,
        "disposed_at": now,
        "disposed_by": "deskops",
        "summary": f"closeout verify checked {kind}: " + (", ".join(items) if items else "(nothing found)"),
        "disposition": f"Verdict {verdict}: {reason}",
        "tags": [],
    }
    path = review_dir / f"evidence-{kind}-{n}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    create(root, "ReviewDoc", payload, path=path.relative_to(root).as_posix())


@_operation(writes=True, cli=("closeout", "verify"))
def closeout_verify(*, task: str, root: str = ".") -> dict[str, Any]:
    """Check declared closeout evidence, write evidence receipts, and print the report."""
    root_path = Path(root).resolve()
    row = _task_row(root, task)
    task_id = row["name"]
    payload = read(root, address(row["model"], row["name"]))
    _require_valid_spec_refs([str(item) for item in (payload.get("references") or [])])
    floor = _declared_floor(str(payload.get("task_type") or "task.code"))
    extras = [str(item) for item in (payload.get("closeout_evidence") or []) if str(item) not in floor]
    declared = _order_kinds([*floor, *extras])
    items_by_kind = _evidence_found(root_path, payload, declared)
    for kind in declared:
        _evidence_receipt(
            root_path,
            row=row,
            task_id=task_id,
            kind=kind,
            items=items_by_kind.get(kind, []),
            accepted=bool(items_by_kind.get(kind)),
        )
    found = [kind for kind in declared if items_by_kind.get(kind)]

    def _required_ok(kind: str) -> bool:
        if kind in {"atom", "materialization"}:
            return bool(items_by_kind.get("atom") or items_by_kind.get("materialization"))
        return bool(items_by_kind.get(kind))

    ok = all(_required_ok(kind) for kind in floor)
    summary = f"esta tarea declaró {', '.join(declared) or 'nada'}; encontré {', '.join(found) or 'nada'}"
    report = {
        "task_id": task_id,
        "ok": ok,
        "declared": declared,
        "found": found,
        "summary": summary,
        "alerts": _time_budget_alerts(root_path, task_id),
        "findings": [],
        "pill_notices": _pill_notices(root_path, task_id),
    }
    if not ok:
        print(summary, file=sys.stderr)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    raise SystemExit(0 if ok else 1)


def _minutes(seconds: float) -> str:
    return f"{seconds / 60:.0f}"


def _run_seconds(run: dict[str, Any]) -> float | None:
    """A finished run's duration from its RunDoc timestamps (None while it runs or when unparseable)."""
    try:
        started = datetime.fromisoformat(str(run.get("started_at") or ""))
        ended = datetime.fromisoformat(str(run.get("ended_at") or ""))
    except ValueError:
        return None
    return max((ended - started).total_seconds(), 0.0)


def _validation_seconds(root: Path, run: dict[str, Any]) -> float | None:
    """``validation_seconds`` from the run's ``result.json``, when the runtime wrote it."""
    result = root / str(run.get("run_dir") or "") / "result.json"
    if not str(run.get("run_dir") or "") or not result.is_file():
        return None
    try:
        value = json.loads(result.read_text(encoding="utf-8")).get("validation_seconds")
    except (ValueError, AttributeError):
        return None
    return float(value) if isinstance(value, int | float) else None


def _time_budget_alerts(root: Path, task_id: str) -> list[str]:
    """One alert per finished run of the task that took longer than ``time_budget_minutes``
    (config), saying how much of it was validation when the run reported it. None without the key."""
    from sldb.api import indexed_documents

    from ._comun import _config

    budget = _config(root).get("time_budget_minutes")
    if not isinstance(budget, int | float) or budget <= 0:
        return []
    alerts = []
    for row in indexed_documents(_store(str(root))):
        if row["model"] != "RunDoc":
            continue
        run = read(str(root), address(row["model"], row["name"]))
        seconds = _run_seconds(run) if str(run.get("task_id") or "") == task_id else None
        if seconds is None or seconds <= budget * 60:
            continue
        alert = f"run {row['name']}: {_minutes(seconds)} min, presupuesto {budget:g} min"
        validation = _validation_seconds(root, run)
        if validation is not None and seconds:
            alert += f" ({_minutes(validation)} min en validación, {validation / seconds:.0%})"
        alerts.append(alert)
    return sorted(alerts)


def _pill_notices(root: Path, task_id: str) -> list[str]:
    """One line per pill whose work is this task: closing it is when the pill must end (its exit)."""
    from sldb.api import indexed_documents

    notices = []
    for row in indexed_documents(_store(str(root))):
        if row["model"] != "PillDoc":
            continue
        pill = read(str(root), address(row["model"], row["name"]))
        if str(pill.get("work") or "") == task_id:
            notices.append(f"{row['name']}: exit={pill.get('exit') or '?'}")
    return sorted(notices)


def _retire_closed_review_dirs(root: Path, keep: str) -> list[str]:
    removed: list[str] = []
    reviews = root / "desk" / "reviews"
    if not reviews.is_dir():
        return removed
    for directory in sorted(reviews.iterdir()):
        if not directory.is_dir() or directory.name == keep:
            continue
        if not directory.name.startswith("task-"):
            continue
        if (root / "desk" / "tasks" / f"{directory.name}.md").exists():
            continue
        if (root / "desk" / "drawer" / "tasks" / f"{directory.name}.md").exists():
            continue
        shutil.rmtree(directory)
        removed.append(directory.relative_to(root).as_posix())
    return removed


def _commit(root: Path, paths: list[str], message: str) -> str:
    ordered = list(dict.fromkeys(paths))
    stageable: list[str] = []
    for rel in ordered:
        p = root / rel
        if p.exists():
            _git(root, "add", "-A", "--", rel)
            stageable.append(rel)
        elif _in_head(root, rel) or _staged_under(root, rel):
            _git(root, "add", "-A", "--", rel)
            stageable.append(rel)
    known = [rel for rel in stageable if _staged_under(root, rel)]
    if not known:
        raise OperationError("nothing to commit for the closeout")
    result = _git(root, "commit", "-m", message, "--", *known)
    if result.returncode != 0:
        raise OperationError(result.stderr.strip() or result.stdout.strip() or "git commit failed")
    return _git(root, "rev-parse", "HEAD").stdout.strip()


def _trailers(task_id: str, mode: str, reason: str, refs: list[str], **extra: Any) -> str:
    lines = [
        f"Task-Id: {task_id}",
        f"Closeout-Mode: {mode}",
        f"Closeout-Reason: {reason}",
        *[f"Closeout-Ref: {ref}" for ref in refs],
    ]
    for key, value in extra.items():
        label = "-".join(part.capitalize() for part in key.split("_"))
        if isinstance(value, list):
            lines.extend(f"{label}: {item}" for item in value)
        elif value:
            lines.append(f"{label}: {value}")
    return "\n".join(lines)


def _record_task(root: Path, rel: str, task_id: str) -> None:
    """Commit a task's pending body before closing it, so the closing commit records its history."""
    if not (root / rel).is_file():
        return
    status = _git(root, "status", "--porcelain", "--", rel)
    if not status.stdout.strip():
        return
    _git(root, "add", "--", rel)
    result = _git(root, "commit", "-m", f"record: {task_id}", "--", rel)
    if result.returncode != 0:
        raise OperationError(result.stderr.strip() or result.stdout.strip() or "git record commit failed")


def _require_no_heirs(root: str | Path, task_id: str) -> None:
    """A close deletes the task; refuse while another task still inherits from it (its
    inherited fields would vanish with it)."""
    from sldb.api import indexed_documents

    from ..documents import is_task_model

    heirs = []
    for doc in indexed_documents(_store(str(root))):
        if doc["name"] == task_id or not is_task_model(str(root), doc["model"]):
            continue
        if task_id in [
            str(item) for item in read(str(root), address(doc["model"], doc["name"])).get("inherits_from") or []
        ]:
            heirs.append(doc["name"])
    if heirs:
        raise OperationError(
            f"{task_id} cannot close: {', '.join(sorted(heirs))} inherit from it (inherits_from).",
            fix=f"edit task {sorted(heirs)[0]} inherits_from '[...]' without {task_id}",
        )


def _require_no_open_questions(root: str | Path, task_id: str) -> None:
    """A close deletes the task; refuse while one of its questions is open (it would be orphaned)."""
    from .hitl import _rows  # hitl imports interface, which imports this module

    pending = []
    for row in _rows(root, "QuestionDoc", task_id):
        data = read(str(root), address("QuestionDoc", row["name"]))
        if data.get("status") == "open":
            pending.append((row["name"], str(data.get("title") or "")))
    if pending:
        listed = "; ".join(f"{name} ({title})" for name, title in sorted(pending))
        raise OperationError(
            f"{task_id} cannot close with open questions: {listed}.",
            fix=f'answer {sorted(pending)[0][0]} --text "<respuesta>"',
        )


def _delete_for_close(root: Path, row: dict[str, str], *, paths: list[str] | None = None) -> list[str]:
    rel = row["path"]
    task_id = row["name"]
    _require_no_heirs(root, task_id)
    from .hitl import retire_decisions  # C6: decisions end with their task; durable ones become atoms

    decision_paths = retire_decisions(root, task_id)
    _record_task(root, rel, task_id)
    if (root / rel).exists():
        (root / rel).unlink()
    removed = _retire_closed_review_dirs(root, keep=task_id)
    commit_paths = [rel, *removed, *decision_paths, *list(paths or [])]
    reviews_rel = f"desk/reviews/{task_id}"
    if (root / reviews_rel).is_dir():
        commit_paths.append(reviews_rel)
    return commit_paths


def _task_refs(root: Path, row: dict[str, str]) -> list[str]:
    """The task's ``references``, read before the close deletes it."""
    return [str(item) for item in read(root, address(row["model"], row["name"])).get("references") or []]


_SPEC_REF = re.compile(r"spec:[A-Za-z0-9][A-Za-z0-9._:/-]*")


def _spec_ids(refs: list[str]) -> list[str]:
    """The spec element ids a task implements (``spec:<id>`` references), in order, once each."""
    return list(dict.fromkeys(ref.strip()[5:] for ref in refs if ref.strip().startswith("spec:")))


def _require_valid_spec_refs(refs: list[str]) -> None:
    """A ``spec:`` reference names one element: not blank, no spaces. Refused before closing."""
    bad = [ref for ref in refs if ref.strip().startswith("spec:") and not _SPEC_REF.fullmatch(ref.strip())]
    if bad:
        raise OperationError(
            f"Invalid spec reference: {', '.join(repr(ref) for ref in bad)} (spec:<element id>, no spaces)",
            fix="deskops edit task <id> references",
        )


def _name_in_target(root: Path, target: Path) -> str:
    """This repo's id in ``target``'s registry (the entry whose checkout is this one), else this
    desk's ``project_identity``: the name the receiving desk knows this repo by."""
    from ._comun import _config, _registry_entries

    here = root.resolve()
    for entry in _registry_entries(target / "desk", target):
        if entry["root"] is not None and Path(entry["root"]).resolve() == here:
            return str(entry["id"]).removeprefix("repo-")
    return str(_config(root).get("project_identity") or here.name)


def _notice_refs(root: Path, refs: list[str], sha: str) -> tuple[str, list[str], list[str]]:
    """The commit, tests and materializations of a close notice, in the receiver's terms: when the
    closing repo is not specIR, each one is ``repo-<name>:<sha|path>`` (another repo's test keeps its
    repo, with the ``repo-`` prefix); specIR closing its own task sends them as they are."""
    tests = [ref for ref in refs if _is_test_file(root, ref)]
    materializations = [ref for ref in refs if _is_materialization_ref(root, ref)]
    target = _registered_repo_root(root, "specir")
    if target is None or Path(target).resolve() == root.resolve():
        return sha, tests, materializations
    name = _name_in_target(root, Path(target))

    def qualified(ref: str) -> str:
        match = _REPO_PATH.fullmatch(ref.strip())
        if match:
            return f"repo-{match['repo'].removeprefix('repo-')}:{match['path']}"
        return f"repo-{name}:{ref.strip()}"

    return f"repo-{name}:{sha}", [qualified(ref) for ref in tests], [qualified(ref) for ref in materializations]


def _avisar_spec(root: Path, task_id: str, refs: list[str], sha: str) -> dict[str, Any] | None:
    """Tell specIR which spec elements (``spec:<id>`` references) a closing commit implements.

    Contract of specIR's M6: title ``cerrada: <task>``, kind suggestion, a YAML body with ``task``,
    ``commit``, ``tests``, ``materializations`` and ``implements``. None when the task names no
    element; a failed send is reported, never raised: the close stands.
    """
    ids = _spec_ids(refs)
    if not ids:
        return None
    from .mensajes import message_send  # mensajes imports interface, which imports this module

    commit, tests, materializations = _notice_refs(root, refs, sha)
    body = yaml.safe_dump(
        {"task": task_id, "commit": commit, "tests": tests, "materializations": materializations, "implements": ids},
        sort_keys=False,
        allow_unicode=True,
    )
    try:
        sent = message_send(body, title=f"cerrada: {task_id}", kind="suggestion", to="specir", root=str(root))
    except Exception as exc:  # noqa: BLE001 - the close is already committed
        return {"ok": False, "ids": ids, "error": str(exc)}
    return {"ok": True, "ids": ids, "path": sent.get("path")}


def _cleaned_list(values: list[str] | None) -> list[str]:
    """A repeated CLI flag as plain strings, blanks dropped."""
    return [str(item).strip() for item in (values or []) if str(item).strip()]


def _require_reason(reason: str, message: str) -> str:
    """The mode's --reason, stripped; the refusal carries the mode's own message."""
    clean = reason.strip()
    if not clean:
        raise OperationError(message)
    return clean


def _require_refs(root: Path, raw: list[str] | None, hint: str, resolves: Callable[[Path, str], bool]) -> list[str]:
    """The mode's --ref flags, each resolving by its own rule; the refusal names what does not."""
    refs = _cleaned_list(raw)
    unresolved = [item for item in refs if not resolves(root, item)]
    if unresolved:
        raise OperationError(f"Unresolvable --ref: {', '.join(unresolved)} ({hint})")
    return refs


def _ancestor_or_url(root: Path, ref: str) -> bool:
    return _is_ancestor(root, ref) or bool(_URL.fullmatch(ref))


_MISSING_COMMIT_REF = "Resolved-by needs at least one --ref naming a commit that is HEAD or an ancestor"


def _require_commit_refs(root: Path, raw: list[str] | None) -> list[str]:
    """Resolved-by refs: at least one, each a commit or URL, one of them an ancestor commit."""
    refs = _cleaned_list(raw)
    if not refs:
        raise OperationError(_MISSING_COMMIT_REF)
    _require_refs(root, refs, "need a commit that is HEAD or an ancestor", _ancestor_or_url)
    if not any(_is_ancestor(root, item) for item in refs):
        raise OperationError(_MISSING_COMMIT_REF)
    return refs


def _require_authorized_by(authorized_by: str | None) -> str:
    if authorized_by is None:
        return ""
    clean = authorized_by.strip()
    if not clean:
        raise OperationError("--authorized-by needs a non-empty name")
    return clean


def _require_resolved_tests(root: Path, tests: list[str]) -> None:
    for item in tests:
        if not (root / item).is_file() and not _COMMIT.fullmatch(item):
            raise OperationError(f"Unresolvable --test: {item}")


def _require_task_evidence(floor: list[str], tests: list[str], validations: list[str], authorized: str) -> None:
    if "tests" in floor and not tests and not validations and not authorized:
        raise OperationError("Resolved-by needs --test (or --validation) for this task type")


def _resolved_by_body(
    task_id: str, reason: str, refs: list[str], tests: list[str], validations: list[str], authorized: str
) -> str:
    body = _trailers(
        task_id,
        "resolved-by",
        reason,
        refs,
        closeout_test=tests,
        closeout_validation=[*validations],
    )
    if authorized:
        body += f"\nCloseout-Authorized-By: {authorized}\nCloseout-Review: none (manual authorized close)"
    return body


@_operation(writes=True, cli=("closeout", "commit"))
def closeout_commit(
    extra_paths: list[str] | None = None,
    *,
    task: str,
    root: str = ".",
    no_run: bool = False,
    reason: str = "",
    paths: list[str] | None = None,
) -> dict[str, Any]:
    """Verify the task's declared evidence, then create the tool-made closing commit."""
    root_path = Path(root).resolve()
    row = _task_row(root, task)
    _require_no_heirs(root, row["name"])
    task_id = row["name"]
    _require_no_open_questions(root, task_id)
    taken = take_transition(
        _store(root),
        address(row["model"], row["name"]),
        relation="task_completes",
        pythonpath=str(root_path),
        dry_run=True,
    )
    if not taken.taken:
        blocked = "; ".join(_finding_text(finding) for finding in taken.findings) or (
            f"task {task_id} is not at ritual-closeout or its closeout gate is not satisfied"
        )
        raise OperationError(
            f"{blocked}\nSi la obra ya está en la historia: closeout resolved-by --task {task_id}. "
            f"Si el tema ya no existe: closeout supersede --task {task_id}.",
            fix=f"closeout verify --task {task_id}",
        )
    task_refs = _task_refs(root_path, row)
    all_paths = [*(paths or []), *(extra_paths or [])]
    commit_paths = _delete_for_close(root_path, row, paths=all_paths)
    clean_reason = reason.strip() or "closed"
    message = (
        f"closeout: {task_id}\n\n"
        + _trailers(
            task_id,
            "manual",
            clean_reason,
            [],
            reviews_path=f"desk/reviews/{task_id}",
        )
        + "\n"
    )
    commit = _commit(root_path, commit_paths, message)
    _rebuild(root_path)
    notice = _avisar_spec(root_path, task_id, task_refs, commit)
    return {"task": task_id, "commit": commit, "mode": "manual", "spec_notice": notice}


@_operation(writes=True, cli=("closeout", "supersede"))
def closeout_supersede(
    extra_paths: list[str] | None = None,
    *,
    task: str,
    reason: str,
    ref: list[str] | None = None,
    root: str = ".",
    paths: list[str] | None = None,
    message: str = "",
) -> dict[str, Any]:
    """Close a task whose subject no longer exists, with a reason and a resolvable ref."""
    root_path = Path(root).resolve()
    clean_reason = _require_reason(reason, "Supersede needs a non-empty --reason")
    refs = _require_refs(root_path, ref, "need an ancestor commit or an existing path", _ref_resolves)
    row = _task_row(root, task)
    _require_no_heirs(root, row["name"])
    task_id = row["name"]
    commit_paths = _delete_for_close(root_path, row, paths=[*(paths or []), *(extra_paths or [])])
    subject = message.strip() or f"closeout: {task_id}"
    body = _trailers(task_id, "superseded", clean_reason, refs)
    commit = _commit(root_path, commit_paths, f"{subject}\n\n{body}\n")
    _rebuild(root_path)
    return {"task": task_id, "commit": commit, "mode": "superseded"}


@_operation(writes=True, cli=("closeout", "resolved-by"))
def closeout_resolved_by(
    extra_paths: list[str] | None = None,
    *,
    task: str,
    reason: str,
    ref: list[str] | None = None,
    root: str = ".",
    test: list[str] | None = None,
    validation: list[str] | None = None,
    authorized_by: str | None = None,
    paths: list[str] | None = None,
    message: str = "",
) -> dict[str, Any]:
    """Close a task whose work already entered the history, naming an ancestor commit and a test."""
    root_path = Path(root).resolve()
    clean_reason = _require_reason(reason, "Resolved-by needs a non-empty --reason")
    authorized = _require_authorized_by(authorized_by)
    refs = _require_commit_refs(root_path, ref)
    tests = _cleaned_list(test)
    validations = _cleaned_list(validation)
    _require_resolved_tests(root_path, tests)
    row = _task_row(root_path, task)
    _require_no_heirs(root, row["name"])
    task_id = row["name"]
    payload = read(root_path, address(row["model"], row["name"]))
    floor = _declared_floor(str(payload.get("task_type") or "task.code"))
    _require_task_evidence(floor, tests, validations, authorized)
    task_refs = _task_refs(root_path, row)
    commit_paths = _delete_for_close(root_path, row, paths=[*(paths or []), *(extra_paths or [])])
    subject = message.strip() or f"closeout: {task_id}"
    body = _resolved_by_body(task_id, clean_reason, refs, tests, validations, authorized)
    commit = _commit(root_path, commit_paths, f"{subject}\n\n{body}\n")
    _rebuild(root_path)
    notice = _avisar_spec(root_path, task_id, task_refs, commit)
    return {"task": task_id, "commit": commit, "mode": "resolved-by", "spec_notice": notice}


@_operation(writes=True, cli=("closeout", "retire"))
def closeout_retire(
    extra_paths: list[str] | None = None,
    *,
    task: str,
    reason: str,
    ref: list[str] | None = None,
    root: str = ".",
    paths: list[str] | None = None,
) -> dict[str, Any]:
    """Remove a task that was already resolved before the ritual lifecycle."""
    root_path = Path(root).resolve()
    clean_reason = _require_reason(reason, "Retire needs a non-empty --reason saying why the task is already resolved")
    refs = _require_refs(root_path, ref, "need a commit that is HEAD or an ancestor", _is_ancestor)
    row = _task_row(root_path, task)
    _require_no_heirs(root, row["name"])
    task_id = row["name"]
    commit_paths = _delete_for_close(root_path, row, paths=[*(paths or []), *(extra_paths or [])])
    body = _trailers(task_id, "legacy-resolved", clean_reason, refs)
    commit = _commit(root_path, commit_paths, f"closeout: {task_id}\n\n{body}\n")
    _rebuild(root_path)
    return {"task": task_id, "commit": commit, "mode": "legacy-resolved"}


@_operation(writes=True, cli=("closeout", "defer"))
def closeout_defer(
    extra_paths: list[str] | None = None,
    *,
    task: str,
    reason: str,
    ref: list[str] | None = None,
    root: str = ".",
    paths: list[str] | None = None,
    message: str = "",
) -> dict[str, Any]:
    """Defer a task to the drawer in one commit, naming a reason and any refs."""
    root_path = Path(root).resolve()
    clean_reason = _require_reason(reason, "Defer needs a non-empty --reason saying why the task is deferred")
    refs = _require_refs(root_path, ref, "need an ancestor commit or an existing path", _ref_resolves)
    row = _task_row(root_path, task)
    task_id = row["name"]
    payload = read(root_path, address(row["model"], row["name"]))
    payload["id"] = task_id
    payload["status"] = "deferred"
    payload["current_node"] = ""
    payload["history"] = []
    payload["from_drawer"] = ""
    model_cls = model_type(root, row["model"])
    try:
        validated = model_cls(**payload)
        markdown = render_payload(model_cls, validated.model_dump(mode="json", exclude_none=True))
    except Exception as exc:  # noqa: BLE001
        raise OperationError(f"Task {task_id} cannot be deferred as a drawer task: {exc}") from exc
    old_rel = row["path"]
    target_rel = f"desk/drawer/tasks/{task_id}.md"
    target = root_path / target_rel
    if target.exists():
        raise OperationError(f"Drawer task already exists: {target_rel}")
    _record_task(root_path, old_rel, task_id)
    if (root_path / old_rel).exists():
        (root_path / old_rel).unlink()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(markdown.rstrip() + "\n", encoding="utf-8")
    removed = _retire_closed_review_dirs(root_path, keep=task_id)
    commit_paths = [old_rel, target_rel, *removed, *list(paths or []), *list(extra_paths or [])]
    subject = message.strip() or f"desk(drawer): defer {task_id} [skip ci]"
    body = _trailers(task_id, "deferred", clean_reason, refs, drawer_path=target_rel)
    commit = _commit(root_path, commit_paths, f"{subject}\n\n{body}\n")
    _rebuild(root_path)
    return {"task": task_id, "commit": commit, "mode": "deferred", "path": target_rel}
