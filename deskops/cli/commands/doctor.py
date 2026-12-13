"""``deskops doctor`` handler: report what breaks the desk (errors) apart from what only moved (alerts)."""

from __future__ import annotations

import argparse
from pathlib import Path

from deskops.core import doc_access
from deskops.core.about import hitl_alerts
from deskops.core.doc_readability import is_unreadable_by_model
from deskops.core.identity import resolve_registered_root
from deskops.core.lifecycle import hooks_from_text
from deskops.core.paths import package_pythonpath
from deskops.ops import absolute_paths
from deskops.ops.bootstrap import MODEL_REFS, SLDBBootstrap
from deskops.ops.desk_inspection import inspect_desk, modeled_desk_markdown_docs, retired_deskops_models
from deskops.ops.desk_seed import desk_seed_text, seed_desk
from deskops.ops.doctor_findings import (
    REGISTER,
    Findings,
    invalid_document_findings,
    invalid_task_findings,
    invalid_task_paths,
    moved_documents,
    print_findings,
    read_store_check,
    seed_drift,
)
from deskops.ops.foreign_files import open_foreign_tasks, task_warning
from deskops.ops.migrations.sldb_layout import old_layout_message

_IGNORED_MODELED_NAMES = {
    "Board.md",
    "pills.md",
    "execution.md",
    "testing.md",
    "closeout.md",
    "phase.md",
    "README.md",
    "tag-namespaces.yaml",
}


class DoctorCLI:
    """Report what breaks the desk (errors) apart from what only moved (alerts).

    Exit 1 only when an error is left; alerts alone exit 0 and are always printed. `--repair`
    acts on errors only: an alert is not damage, it is registered with `deskops desk update
    --apply`. See `deskops.doctor_findings`.
    """

    def run(self, args: argparse.Namespace) -> int:
        root = Path(args.root).resolve()
        repair = getattr(args, "repair", False)
        inspection = inspect_desk(root)
        desk_dir = root / "desk"
        if inspection.classification == "absent" and not (desk_dir / "config.json").exists():
            print(f"No desk at {root}: this repository has no desk/ (run deskops init to create one).")
            return 0
        findings = Findings()
        if message := old_layout_message(root):
            findings.errors.append(message)
        self._check_structure(root, desk_dir, inspection, repair, findings)
        if desk_dir.exists():
            self._check_documents(root, desk_dir, repair, findings)
            self._check_managed_seeds(root, findings)
            self._check_foreign_files(root, findings)
            self._check_hitl(desk_dir, findings)
            self._check_absolute_paths(root, repair, findings)
            self._check_versioned_config(desk_dir, findings)
            self._check_registry_paths(root, findings)
            self._check_models(root, repair, findings)
        return self._report(findings, repair)

    def _check_structure(self, root: Path, desk_dir: Path, inspection, repair: bool, findings: Findings) -> None:
        missing = [
            rel
            for rel, exists in (
                ("desk/tasks/Board.md", (desk_dir / "tasks" / "Board.md").exists()),
                ("desk/drawer/", (desk_dir / "drawer").exists()),
                ("desk/rituals/phase.md", (desk_dir / "rituals" / "phase.md").exists()),
            )
            if desk_dir.exists() and not exists
        ]
        if missing and repair:
            seed_desk(root)
            findings.fixed.append(f"Scaffolded missing desk/ structure: {', '.join(missing)}")
        elif missing:
            findings.errors.append(f"Missing desk structure: {', '.join(missing)}")
        if inspection.classification == "legacy":
            surfaces = [*inspection.missing_surfaces, *inspection.malformed_surfaces]
            findings.errors.append(
                "Legacy desk detected: "
                + (", ".join(surfaces) if surfaces else "board/task/pill surfaces need explicit migration")
                + ". Migrate with: deskops desk migrate --root <repo>."
            )

    def _check_documents(self, root: Path, desk_dir: Path, repair: bool, findings: Findings) -> None:
        findings.errors += invalid_task_findings(root)
        task_paths = invalid_task_paths(root)
        payload = self._store_check(root, findings)
        if payload is None:
            return
        findings.errors += [
            f"Invalid desk document: {rel}: {what}"
            for rel, what in invalid_document_findings(payload)
            if rel not in task_paths
        ]
        docs = read_store_check(root, payload)
        modeled = {
            p.resolve() for p in modeled_desk_markdown_docs(root, desk_dir) if p.name not in _IGNORED_MODELED_NAMES
        }
        untracked = sorted(p for p in modeled if p not in docs.tracked)
        moves, gone, untracked = moved_documents(root, docs.missing, untracked)
        findings.alerts += [f"Edited: {d}" for d in docs.changed]
        findings.alerts += [f"Moved: {m}" for m in moves]
        findings.alerts += [f"Not tracked yet: {p.relative_to(root)}" for p in untracked]
        findings.alerts += docs.store_alerts
        findings.lost += docs.lost_receipts
        findings.errors += [
            f"Tracked document is gone: {p.relative_to(root)} (restore it, or untrack it with {REGISTER})" for p in gone
        ]
        findings.errors += [f"Invalid desk document: {d}" for d in docs.unknown]
        findings.errors += docs.store_errors
        findings.errors += self._unreadable(root, docs.by_model)

    def _check_managed_seeds(self, root: Path, findings: Findings) -> None:
        """The managed seeds (the lifecycle graph and its rules) whose desk copy differs from the
        package: what ``deskops desk update --apply`` would rewrite, by the same comparison
        (``seed_desk(apply=False, restore_managed=True)``). One finding per file; an error when a
        lifecycle edge's transition fields differ (``advance`` refuses it), else an alert (b1)."""
        try:
            rewritten = seed_desk(root, apply=False, restore_managed=True).rewritten_paths
        except Exception as exc:
            findings.errors.append(f"Could not compare the desk's managed seeds with the deskops package: {exc}")
            return
        for path in rewritten:
            rel = path.resolve().relative_to(root).as_posix()
            drift = seed_drift(rel, desk_seed_text(root.name, rel), path.read_text(encoding="utf-8"))
            if hooks_from_text(path.read_text(encoding="utf-8")) is not None and set(drift.fields) <= {"sldb"}:
                continue  # only the layout or the write provenance differs on a copy that carries the desk's hooks
            (findings.errors if drift.governs_transition else findings.alerts).append(drift.line)

    def _check_foreign_files(self, root: Path, findings: Findings) -> None:
        """An alert per open task, not task.external, whose files belong to another registered repo."""
        try:
            found = open_foreign_tasks(root)
        except Exception:
            return
        findings.alerts += [task_warning(task_id, repo_id) for task_id, repo_id in found]

    def _check_hitl(self, desk_dir: Path, findings: Findings) -> None:
        """An alert per entry of ``desk/hitl/`` that is not for the human (criterion declared
        as data in ``deskops.about``): the folder holds only top-level Markdown notes for the
        human, so an agent work tray or a machine artifact there is misplaced work. An alert,
        never an error: doctor reports it and moves nothing (drafts go to ``desk/drawer/``)."""
        findings.alerts += hitl_alerts(desk_dir)

    def _check_absolute_paths(self, root: Path, repair: bool, findings: Findings) -> None:
        """An alert per absolute path in a desk document; ``--repair`` rewrites those the store's
        links and the registry resolve (``deskops.absolute_paths``). The exit code never changes."""
        try:
            report = absolute_paths.check(root, repair=repair)
        except Exception as exc:
            findings.alerts.append(f"Could not check the desk for absolute paths: {exc}")
            return
        findings.alerts += report.alerts
        findings.fixed += report.fixed

    def _check_versioned_config(self, desk_dir: Path, findings: Findings) -> None:
        """An alert per absolute path or ``credential.helper`` in the versioned ``desk/config.json``:
        machine paths and credentials belong in the unversioned ``config.local.json`` (moved with
        ``deskops config set --local``). The local file itself is never scanned. Exit code unchanged."""
        from deskops.core.config import versioned_config_findings

        findings.alerts += versioned_config_findings(desk_dir)

    def _check_registry_paths(self, root: Path, findings: Findings) -> None:
        """An alert per entry of the desk's registry (``desk/registry``) whose ``path`` does not
        resolve on this machine: its id, the stored path and the absolute path tried. The exit
        code never changes; the entry is fixed by its owner (``deskops repo remove`` + ``register``)."""
        try:
            repositories = doc_access.registered_repositories(root)
        except Exception as exc:
            findings.alerts.append(f"Could not read the desk registry: {exc}")
            return
        for repository in repositories:
            stored = str(repository.get("path") or "")
            tried = resolve_registered_root(root, stored)
            if tried is not None and tried.is_dir():
                continue
            repo_id = repository.get("id") or "(no id)"
            findings.alerts.append(
                f"Registry entry '{repo_id}' does not resolve on this machine: "
                f"path '{stored}' -> {tried if tried is not None else '(empty path)'}"
            )

    def _store_check(self, root: Path, findings: Findings) -> dict | None:
        from sldb.api import check_store

        try:
            # The desk's model classes import from the running deskops package, wherever the
            # caller happens to stand: without this, sldb only puts the cwd on the path, so a
            # doctor run from another checkout (a clean worktree) cannot import ReviewDoc,
            # the Task*Doc models or AtomAdrDoc and reports them unresolved.
            return check_store(root / ".sldb", root, pythonpath=package_pythonpath())
        except Exception as exc:
            findings.errors.append(f"SLDB store check crashed (likely malformed documents): {exc}")
            return None

    def _unreadable(self, root: Path, by_model: list[tuple[str | None, Path]]) -> list[str]:
        """Documents whose model cannot read their own content: an edit through the model erases it."""
        out = []
        for model_name, doc_path in by_model:
            model = _resolve_deskops_model(model_name)
            if model is None or not doc_path.exists():
                continue
            if fields := is_unreadable_by_model(model, doc_path.read_text(encoding="utf-8")):
                out.append(
                    f"Model cannot read its own document: {doc_path.relative_to(root)} ({model_name}: "
                    f"{', '.join(fields)}). "
                    "Any edit through the model renders these fields back empty; rebuild the text through sldb and "
                    "retrack it."
                )
        return out

    def _check_models(self, root: Path, repair: bool, findings: Findings) -> None:
        store_dir = root / ".sldb"
        if not store_dir.exists():
            return
        bootstrap = SLDBBootstrap()
        try:
            registered = bootstrap._registered_model_names(store_dir)
        except Exception:
            findings.errors.append("Could not read the local .sldb store index; unregistered-model check skipped.")
            return
        try:
            entries = bootstrap._registered_model_entries(store_dir)
        except Exception:
            entries = {}
        if retired := retired_deskops_models(entries):
            findings.errors.append(
                f"Retired deskops models registered: {', '.join(retired)}. "
                f"Remove them with: deskops desk migrate --root {root}."
            )
        if not (unregistered := sorted(name for name in MODEL_REFS if name not in registered)):
            return
        if repair and self._register_models(root):
            findings.fixed.append(f"Registered missing models: {', '.join(unregistered)}")
        else:
            findings.errors.append(f"Unregistered models: {', '.join(unregistered)}. Register them with {REGISTER}.")

    def _register_models(self, root: Path) -> bool:
        try:
            return SLDBBootstrap().init_local_store(root) == 0
        except Exception:
            return False

    def _report(self, findings: Findings, repair: bool) -> int:
        if not (findings.errors or findings.alerts or findings.lost or findings.fixed):
            print("Desk is healthy. No issues found.")
            return 0
        print_findings(findings, repair=repair)
        if not findings.errors:
            alert_count = len(findings.alerts) + len(findings.lost)
            print(f"\nDesk is healthy{f', with {alert_count} alert(s)' if findings.alerts or findings.lost else ''}.")
            return 0
        return 1


def _resolve_deskops_model(name: str | None) -> type | None:
    """The deskops model registered under `name`, or None when it is not ours."""
    if not name:
        return None
    import deskops.core.models as models

    candidate = getattr(models, name, None)
    return candidate if isinstance(candidate, type) else None
