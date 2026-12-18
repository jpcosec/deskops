"""R8 installation and health: scaffold a minimal desk and diagnose/repair its structure."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from sldb.api import check_store, indexed_documents, init_store, install_package, normalize_address

from .. import models
from ..desk import _declared, _ensure_merge_driver, _merge_driver_missing, _seed_text
from ..documents import address, read, update_field
from ..models.registry import package_declaration
from .interface import OperationError, _operation, _store


def _install(root: Path) -> list[str]:
    declared = _declared()
    for folder in declared.folders:
        (root / folder).mkdir(parents=True, exist_ok=True)
    written: list[str] = []
    for seed in declared.seeds:
        path = root / seed.path
        if path.exists():
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(_seed_text(seed, root.name), encoding="utf-8")
        written.append(seed.path)
    return written


@_operation(writes=True, cli=("desk", "install"), surfaces=("cli",))
def desk_install(path: str = ".") -> dict[str, Any]:
    """Scaffold the minimal desk/ surface in a repository, without creating the store."""
    root = Path(path).resolve()
    if not root.is_dir():
        raise OperationError(f"target directory does not exist: {root}")
    written = _install(root)
    return {
        "root": str(root),
        "written": written,
        "desk": str(root / "desk"),
        "store": False,
        "message": "Desk scaffold ready; run 'deskops init' to create the store.",
    }


@_operation(writes=True, surfaces=("cli",))
def bootstrap() -> list[str]:
    """Install or repair sldb and register the deskops models in the global store."""
    global_store = Path.home() / ".sldb"
    if not global_store.exists():
        init_store(Path.home())
    # The global store is a model registry, not a desk: models only, no view seeds.
    try:
        report = install_package(global_store, package_declaration().model_copy(update={"seeds": []}))
    except Exception as exc:  # noqa: BLE001 - a failed registration is a domain refusal
        raise OperationError(f"bootstrap could not register the deskops models in {global_store}: {exc}") from exc
    if report.seeds_conflicts:
        conflicts = ", ".join(report.seeds_conflicts)
        raise OperationError(f"seed conflicts installing the deskops package in {global_store}: {conflicts}")
    return [
        *(f"Registering {name} in {global_store}..." for name in report.models_added),
        "Global deskops model registry is ready.",
    ]


@_operation(writes=True, cli=("desk", "update"), surfaces=("cli",))
def desk_update(*, apply: bool = False, root: str = ".") -> dict[str, Any]:
    """Report the desk/store divergence; ``--apply`` repairs the merge-driver setup."""
    root_path = Path(root).resolve()
    missing = _merge_driver_missing(root_path)
    repaired: list[str] = []
    if apply and missing:
        repaired = _ensure_merge_driver(root_path)
        missing = _merge_driver_missing(root_path)
    drifted = _drifted_lifecycle(root_path)
    old_subjects = _old_review_subjects(root_path)
    if apply:
        for path, text in drifted:
            (root_path / path).write_text(text, encoding="utf-8")
            repaired.append(path)
        drifted = []
        for row, subject in old_subjects:
            update_field(root_path, address("ReviewDoc", row["name"]), "subject", subject)
            repaired.append(row["path"])
        old_subjects = []
    divergences = [
        *missing,
        *(f"{path} differs from the deskops package" for path, _ in drifted),
        *(f"{row['path']}: subject in the old address form (AD08)" for row, _ in old_subjects),
    ]
    return {"root": str(root_path), "divergences": divergences, "repaired": repaired, "changed": bool(repaired)}


def _old_review_subjects(root: Path) -> list[tuple[dict[str, str], str]]:
    """Review receipts whose subject is still ``doc:<Modelo>:<nombre>``, with its canonical form.

    sldb treats both spellings as the same anchor, but AD09 makes the old one an error and the
    task view looks receipts up by the canonical subject.
    """
    found: list[tuple[dict[str, str], str]] = []
    for row in indexed_documents(_store(root)):
        if row["model"] != "ReviewDoc":
            continue
        subject = str(read(root, address("ReviewDoc", row["name"])).get("subject") or "")
        if not subject.startswith("doc:") or subject.startswith("doc:st/"):
            continue
        ref, at, pin = subject[len("doc:"):].partition("@")
        target = normalize_address(ref)
        found.append((row, "doc:" + address(str(target.model), str(target.document)) + at + pin))
    return found


def _drifted_lifecycle(root: Path) -> list[tuple[str, str]]:
    """Lifecycle seeds the package owns whose desk copy was edited; a deleted copy stays deleted."""
    drifted = []
    for seed in _declared().seeds:
        path = root / seed.path
        if not seed.path.startswith("desk/lifecycle/") or not path.is_file():
            continue
        text = _seed_text(seed, root.name)
        if path.read_text(encoding="utf-8") != text:
            drifted.append((seed.path, text))
    return drifted


_REQUIRED_DESK_FILES = (
    "config.json",
    "tasks/Board.md",
    "rituals/phase.md",
    "rituals/execution.md",
    "rituals/testing.md",
    "rituals/closeout.md",
    "drawer/README.md",
)


def _missing_desk_files(root: Path) -> list[str]:
    desk = root / "desk"
    return [f"desk/{name}" for name in _REQUIRED_DESK_FILES if not (desk / name).is_file()]


def _scaffold_check(root: Path) -> tuple[list[str], list[str], list[str]]:
    """Required desk files exist, scaffolding the missing ones; leftovers are errors."""
    if not _missing_desk_files(root):
        return [], [], []
    fixed = [f"scaffolded {path}" for path in _install(root)]
    errors = [f"missing desk file: {path}" for path in _missing_desk_files(root)]
    return errors, [], fixed


def _unreadable_documents(root: Path) -> list[str]:
    errors = []
    for row in indexed_documents(_store(str(root))):
        if getattr(models, row["model"], None) is None:
            continue
        try:
            read(str(root), address(row['model'], row['name']))
        except Exception as exc:  # noqa: BLE001
            errors.append(f"invalid document {row['path']}: {exc}")
    return errors


def _store_check(root: Path) -> tuple[list[str], list[str], list[str]]:
    """The store exists, passes its check, and every known document reads."""
    if not (root / ".sldb").exists():
        return ["missing .sldb store; run 'deskops init'"], [], []
    errors: list[str] = []
    try:
        report = check_store(_store(str(root)), root, pythonpath=str(root))
    except Exception as exc:  # noqa: BLE001
        errors.append(f"store check crashed: {exc}")
    else:
        invalid = (report.get("invalid") or report.get("errors") or []) if isinstance(report, dict) else []
        errors.extend(str(item) for item in invalid)
    errors.extend(_unreadable_documents(root))
    return errors, [], []


def _board_check(root: Path) -> tuple[list[str], list[str], list[str]]:
    """An existing Board.md is tracked; an untracked one warns, it does not fail."""
    if not (root / "desk" / "tasks" / "Board.md").is_file():
        return [], [], []
    tracked = {row["model"] for row in indexed_documents(_store(str(root)))}
    if "BoardDoc" not in tracked:
        return [], ["Board.md is not tracked yet; an edit through the model may not see it"], []
    return [], [], []


_HEALTH_CHECKS = (_scaffold_check, _store_check, _board_check)


def _health(root: Path) -> tuple[list[str], list[str], list[str]]:
    """Run every health check in order; errors, alerts and fixes accumulate."""
    errors: list[str] = []
    alerts: list[str] = []
    fixed: list[str] = []
    for check in _HEALTH_CHECKS:
        check_errors, check_alerts, check_fixed = check(root)
        errors += check_errors
        alerts += check_alerts
        fixed += check_fixed
    return errors, alerts, fixed


@_operation(writes=True, cli=("doctor",))
def doctor(*, root: str = ".", repair: bool = False) -> dict[str, Any]:
    """Diagnose desk structure and documents; ``repair`` repairs what it can.

    Without a ``desk/`` directory returns ``ok: False`` with an error. Otherwise runs the
    health checks (missing required desk files, store validity and document readability, and
    tracked ``Board.md``), collecting separate ``errors``, ``alerts`` and ``fixed`` lists.
    With ``repair`` and errors it initializes a missing ``.sldb`` store, reruns the checks and
    appends further fixes. ``ok`` is true when there are no errors. Raises
    ``OperationError`` (nonzero CLI exit) when there are errors and ``repair`` is not set;
    with ``repair`` returns the result dict (including ``message``) even if errors remain.
    """
    root_path = Path(root).resolve()
    if not (root_path / "desk").exists():
        return {
            "ok": False, "errors": [f"no desk at {root_path}"], "alerts": [], "fixed": [],
            "message": f"No desk at {root_path}: this repository has no desk/ (run deskops init to create one).",
        }
    errors, alerts, fixed = _health(root_path)
    if errors and repair:
        if not (root_path / ".sldb").exists():
            from ..desk import init_desk

            init_desk(root_path)
            fixed.append("initialized .sldb store")
        errors, alerts, extra = _health(root_path)
        fixed.extend(extra)
    ok = not errors
    message = (
        "Desk is healthy. No issues found." if ok and not alerts
        else (
            f"Desk is healthy, with {len(alerts)} alert(s)." if ok
            else "Desk has errors: " + "; ".join(errors)
        )
    )
    result = {"ok": ok, "errors": errors, "alerts": alerts, "fixed": fixed, "message": message}
    if not ok and not repair:
        print(message)
        raise OperationError(message)
    return result


@_operation(writes=True)
def status(*, root: str = ".", repair: bool = False) -> dict[str, Any]:
    """Deprecated alias for ``doctor``."""
    return doctor(root=root, repair=repair)
