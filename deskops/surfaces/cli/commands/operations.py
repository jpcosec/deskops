"""``deskops add``/``edit``/``show``/``list`` handler for artifacts and tasks, over ``DeskopsOperations``."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from deskops.core.models.task_types import closeout_evidence_kinds
from deskops.operations import (
    ARTIFACT_SUBJECTS,
    CLOSEOUT_EVIDENCE_VOCABULARY,
    EXTERNAL_TASK_TYPE,
    CloseoutEvidenceError,
    DeskopsOperations,
    finding_line,
    foreign_repositories,
    normalize_declared_evidence,
    order_evidence_kinds,
    task_warning,
    validated_tag_filters,
)
from deskops.surfaces.cli.parse_input import parse_artifact_input, parse_task_input
from deskops.surfaces.cli.render import normalize, render, render_error


class OperationsCLI:
    def run(self, args: Any) -> int:
        root = Path(getattr(args, "root", ".")).resolve()
        operations = DeskopsOperations(root)
        table = self._dispatch_table()
        handler = table.get((args.command, getattr(args, "subject", None))) or table.get((args.command, None))
        return handler(args, root, operations) if handler is not None else 1

    def _dispatch_table(self) -> dict[tuple[str, Any], Any]:
        """(command, subject) -> handler; ``None`` subject is the per-command fallback (edit/next)."""
        subjects = {meta["subject"] for meta in ARTIFACT_SUBJECTS.values()}
        list_subjects = {meta["list_subject"] for meta in ARTIFACT_SUBJECTS.values()}
        table: dict[tuple[str, Any], Any] = {
            ("add", "task"): self._add_task,
            ("bind", "pill"): self._bind_pill,
            ("edit", None): self._edit,
            ("next", None): self._next_action,
            ("list", "tasks"): self._list_tasks,
            ("list", "atoms"): self._list_atoms_artifacts,
            ("show", "task"): self._show_task,
            ("advance", "task"): self._advance,
        }
        table.update({("add", subject): self._add_artifact for subject in subjects})
        table.update({("list", subject): self._list_atoms_artifacts for subject in list_subjects})
        table.update({("show", subject): self._show_artifact for subject in subjects})
        return table

    def _add_task(self, args: Any, root: Path, operations: DeskopsOperations) -> int:
        payload = parse_task_input(args)
        registry = operations.registered_task_types()
        task_type = self._resolve_task_type(payload, registry)
        if task_type is None:
            return 1
        payload["task_type"] = task_type
        if not self._apply_declared_evidence(payload, registry[task_type]):
            return 1
        payload, drawer_source = self._attach_drawer_source(args, payload, operations)
        if payload is None:
            return 1
        bundle = operations.create_task_bundle(payload)
        print(f"Created task bundle {bundle.task_id}")
        print(f"Task: {bundle.task_path}")
        self._warn_foreign_repositories(root, payload, task_type, bundle.task_id)
        if drawer_source is not None:
            print(f"From drawer: {drawer_source} (kept; remove it by hand once the task supersedes it)")
        return 0

    @staticmethod
    def _resolve_task_type(payload: dict[str, Any], registry: dict[str, Any]) -> str | None:
        """The requested task type if registered, else the task.code default (None = already reported)."""
        requested_type = str(payload.get("task_type") or "").strip()
        if not requested_type:
            print("Note: no --task-type given; defaulting to task.code.")
            return "task.code"
        if requested_type not in registry:
            print(
                f"Error: '{requested_type}' is not a registered task type. "
                f"Registered types: {', '.join(sorted(registry))}."
            )
            return None
        return requested_type

    @staticmethod
    def _apply_declared_evidence(payload: dict[str, Any], type_model: Any) -> bool:
        """Merge declared closeout evidence over the type floor; False when already reported as an error."""
        type_evidence = list(closeout_evidence_kinds(type_model) or ())
        try:
            declared = normalize_declared_evidence(payload.get("closeout_evidence"))
        except CloseoutEvidenceError as exc:
            print(f"Error: {exc}")
            return False
        if not declared:
            payload["closeout_evidence"] = []
            return True
        floor = [kind for kind in type_evidence if kind in CLOSEOUT_EVIDENCE_VOCABULARY]
        missing = [kind for kind in floor if kind not in declared]
        if missing:
            print(
                f"Error: --evidence removes closeout evidence the task type requires: "
                f"{', '.join(missing)}. The type's evidence is a floor; add those kinds or drop --evidence."
            )
            return False
        payload["closeout_evidence"] = order_evidence_kinds([*type_evidence, *declared])
        return True

    @staticmethod
    def _attach_drawer_source(
        args: Any, payload: dict[str, Any], operations: DeskopsOperations
    ) -> tuple[dict[str, Any] | None, Any]:
        """Attach the --from-drawer source to the payload; (None, None) when already reported as an error."""
        drawer_selector = getattr(args, "from_drawer", None)
        if not drawer_selector:
            raw_drawer = payload.get("from_drawer")
            drawer_selector = str(raw_drawer) if raw_drawer else None
        if not drawer_selector:
            return payload, None
        try:
            drawer_source = operations.resolve_drawer_source(drawer_selector)
        except (FileNotFoundError, ValueError) as exc:
            print(f"Error: {exc}")
            return None, None
        return operations.attach_drawer_source(payload, drawer_source), drawer_source

    @staticmethod
    def _warn_foreign_repositories(root: Path, payload: dict[str, Any], task_type: str, task_id: str) -> None:
        """Warn about files in foreign repos, except for external task types."""
        if task_type == EXTERNAL_TASK_TYPE:
            return
        for repo_id in foreign_repositories(root, payload.get("files")):
            print(task_warning(task_id, repo_id))

    def _add_artifact(self, args: Any, root: Path, operations: DeskopsOperations) -> int:
        artifact_subjects = {meta["subject"]: aid for aid, meta in ARTIFACT_SUBJECTS.items()}
        artifact_id = artifact_subjects[args.subject]
        payload = parse_artifact_input(artifact_id, args)
        if args.subject == "atom":
            conv = str(payload.get("conversation_ref") or "").strip()
            if conv:
                payload["conversation_ref"] = conv
                for existing in operations.list_artifacts(artifact_id):
                    if str(existing.get("conversation_ref") or "").strip() == conv:
                        print(
                            f"ya existe {existing.get('id')} con conversation_ref {conv}",
                            file=sys.stderr,
                        )
                        return 1
            else:
                payload.pop("conversation_ref", None)
        record = operations.create_artifact(artifact_id, payload)
        print(f"Created {record.kind} {record.doc_id}")
        print(f"Path: {record.path}")
        if args.subject == "repository":
            print(
                "Note: this is a local repository artifact. Use 'deskops repo register' for canonical ecosystem "
                "registration."
            )
        return 0

    def _edit(self, args: Any, root: Path, operations: DeskopsOperations) -> int:
        try:
            record = operations.edit_artifact_field(args.subject, args.selector, args.field, args.value)
        except (FileNotFoundError, ValueError) as exc:
            print(f"Error: {exc}")
            return 1
        field_name = args.field.replace("-", "_")
        payload = {
            "kind": record.kind,
            "doc_id": record.doc_id,
            "field": field_name,
            "path": str(record.path),
            "dropped_tags": record.dropped_tags,
        }

        def _text(_data: Any) -> str:
            lines = [f"Updated {record.kind} {record.doc_id} field {field_name}", f"Path: {record.path}"]
            for item in record.dropped_tags:
                lines.append(f"Dropped tag {item['tag']!r}: {item['reason']}")
            return "\n".join(lines)

        return render(payload, args.format, _text)

    def _bind_pill(self, args: Any, root: Path, operations: DeskopsOperations) -> int:
        try:
            record, pill_id, changed = operations.bind_pill_to_task(args.task, args.pill)
        except (FileNotFoundError, ValueError) as exc:
            print(f"Error: {exc}")
            return 1
        verb = "Bound" if changed else "Already bound"
        print(f"{verb} pill {pill_id} to task {record.doc_id}")
        print(f"Path: {record.path}")
        return 0

    def _next_action(self, args: Any, root: Path, operations: DeskopsOperations) -> int:
        tags = validated_tag_filters(root, getattr(args, "tag", None))
        try:
            if getattr(args, "diagram", False):
                print(operations.render_next_action_diagram())
                return 0
            report = operations.next_action_report(
                getattr(args, "task_id", None), host=getattr(args, "host", None), tags=tags
            )
        except (FileNotFoundError, ValueError) as exc:
            print(f"Error: {exc}")
            return 1
        self._print_next_action_report(report, why=getattr(args, "why", False))
        return 0

    def _list_tasks(self, args: Any, root: Path, operations: DeskopsOperations) -> int:
        tags = validated_tag_filters(root, getattr(args, "tag", None))
        tasks = operations.list_tasks(host=getattr(args, "host", None), tags=tags)
        repo_routes = operations.list_repo_task_routes() if getattr(args, "include_repos", False) else []
        # `host`/`owner` are derived from the task's tags, so they are not Task fields: add them
        # to the machine-readable payload (None when the task carries no such tag).
        payload_tasks = [{**normalize(task), "host": task.host, "owner": task.owner} for task in tasks]
        payload: dict[str, Any] = {"tasks": payload_tasks}
        if getattr(args, "include_repos", False):
            payload["repo_routes"] = repo_routes
        return render(payload, args.format, lambda _data: self._format_task_list(tasks, repo_routes))

    def _list_atoms_artifacts(self, args: Any, root: Path, operations: DeskopsOperations) -> int:
        list_artifacts = {meta["list_subject"]: artifact_id for artifact_id, meta in ARTIFACT_SUBJECTS.items()}
        if args.command == "list" and args.subject == "atoms":
            try:
                axis, payloads = operations.list_atoms(
                    getattr(args, "axis_value", None),
                    getattr(args, "conv", None),
                    getattr(args, "atom_type", None),
                    bool(getattr(args, "all", False)),
                )
            except (FileNotFoundError, ValueError) as exc:
                return render_error(
                    str(exc),
                    args.format,
                    type_name=type(exc).__name__,
                    text=f"Error: {exc}",
                )
            return render(
                {"axis": axis, "atoms": payloads},
                args.format,
                lambda _data: self._format_artifact_list(payloads, axis=axis),
            )
        if args.command == "list" and args.subject in list_artifacts:
            artifact_id = list_artifacts[args.subject]
            payloads = operations.list_artifacts(artifact_id)
            return render(
                {args.subject: payloads},
                args.format,
                lambda _data: self._format_artifact_list(payloads),
            )

    def _show_task(self, args: Any, root: Path, operations: DeskopsOperations) -> int:
        task, gates = operations.show_task(args.task_id)
        if task is None:
            return render_error(
                f"No task found for {args.task_id}",
                args.format,
                type_name="DomainError",
            )
        payload = normalize(task)
        payload["lifecycle_gates"] = normalize(gates)
        return render(payload, args.format, lambda _data: self._format_task_detail(task, gates))

    def _show_artifact(self, args: Any, root: Path, operations: DeskopsOperations) -> int:
        show_artifacts = {meta["subject"]: aid for aid, meta in ARTIFACT_SUBJECTS.items()}
        artifact_id = show_artifacts[args.subject]
        try:
            payload = operations.show_artifact(artifact_id, args.doc_id)
            if args.subject == "atom":
                # The files that cite the atom, as `deskops atoms citations --write` recorded them.
                cited_by = operations.atoms.cited_by(str(payload["id"]))
                if cited_by:
                    payload["cited_by"] = cited_by
        except (FileNotFoundError, ValueError) as exc:
            return render_error(
                str(exc),
                args.format,
                type_name=type(exc).__name__,
                text=f"Error: {exc}",
            )
        return render(
            payload,
            args.format,
            lambda _data: self._format_artifact_detail(args.subject, payload),
        )

    def _advance(self, args: Any, root: Path, operations: DeskopsOperations) -> int:
        from deskops.operations import HookDefinitionError, LifecycleGraphMissing

        back = bool(getattr(args, "back", False))
        reason = getattr(args, "reason", None)
        if reason is not None and not back:
            print("Error: --reason only goes with --back.", file=sys.stderr)
            return 2
        if back and not (reason or "").strip():
            print('Error: --back needs --reason "<text>" (why the task goes back).', file=sys.stderr)
            return 2
        try:
            task, result = operations.advance_task(args.task_id, back_reason=reason.strip() if back else None)
        except (LifecycleGraphMissing, HookDefinitionError) as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1
        if task is None:
            print(f"No task found for {args.task_id}", file=sys.stderr)
            return 1
        print(f"Task: {task.id}")
        print(f"Status: {task.status}")
        print(f"Current node: {task.current_node}")
        print(f"Message: {result.message}")
        return 1 if result.blocked else 0


    def _print_next_action_report(self, report: dict[str, Any], *, why: bool = False) -> None:
        kind = report.get("kind")
        if kind == "no_board_task":
            self._print_no_board_task(report)
        elif kind == "multiple_board_tasks":
            self._print_multiple_board_tasks(report)
        else:
            self._print_single_task_report(report, why=why)

    @staticmethod
    def _print_suggested_commands(report: dict[str, Any]) -> None:
        print("Suggested commands:")
        for command in report["suggested_commands"]:
            print(command)

    def _print_no_board_task(self, report: dict[str, Any]) -> None:
        print("Next:")
        print(f"No active task is routed by {report['board']}.")
        self._print_suggested_commands(report)

    def _print_multiple_board_tasks(self, report: dict[str, Any]) -> None:
        print("Next:")
        print(f"Multiple active tasks are routed by {report['board']}; pass a task selector.")
        print("Routed tasks:")
        for task in report["tasks"]:
            owner = f" | owner: {task['owner']}" if task.get("owner") else ""
            print(f"- {task['id']} | {task['status']} | {task['title']} | host: {task.get('host') or '-'}{owner}")
        self._print_suggested_commands(report)

    def _print_single_task_report(self, report: dict[str, Any], *, why: bool) -> None:
        self._print_report_task_header(report)
        print(f"Phase: {report['phase']}")
        self._print_report_requirements(report, why=why)
        self._print_report_outcome(report)

    @staticmethod
    def _print_report_task_header(report: dict[str, Any]) -> None:
        task = report["task"]
        print(f"Task: {task['id']}")
        print(f"Title: {task['title']}")
        print(f"Status: {task['status']}")
        print(f"Current node: {task['current_node']}")
        for label, key in (("Task type", "task_type"), ("Host", "host"), ("Owner", "owner")):
            if task.get(key):
                print(f"{label}: {task[key]}")
        if task.get("inherits_from"):
            print("Inherits from:")
            for item in task["inherits_from"]:
                print(f"- {item}")

    @staticmethod
    def _print_report_section(heading: str, items: Any) -> None:
        """Print ``heading`` and ``- item`` lines when there is anything to list."""
        items = list(items or [])
        if not items:
            return
        print(heading)
        for item in items:
            print(f"- {item}")

    def _print_report_requirements(self, report: dict[str, Any], *, why: bool) -> None:
        if report.get("ritual"):
            self._print_report_section("Required ritual:", [report["ritual"]])
        self._print_report_section("Required pills:", report.get("pills"))
        if why:
            self._print_report_section("Why:", report.get("why"))

    def _print_report_outcome(self, report: dict[str, Any]) -> None:
        print("Next actions:")
        for index, action in enumerate(report["next_actions"], start=1):
            print(f"{index}. {action}")
        self._print_report_section("Advance when:", report.get("advance_when"))
        self._print_report_hooks(report)
        self._print_report_dependencies(report)
        self._print_report_section("Blocked by:", [finding_line(f) for f in report.get("findings") or []])
        print("Sources:")
        for label, path in report["sources"].items():
            print(f"- {label}: {path}")

    @staticmethod
    def _print_report_hooks(report: dict[str, Any]) -> None:
        if not report.get("hooks"):
            return
        print("Post-hooks:")
        for relation_type, hooks in report["hooks"].items():
            print(f"- {relation_type}:")
            for hook in hooks:
                print(f"  - {hook['name']}: {' '.join(hook['run'])}")

    @staticmethod
    def _print_report_dependencies(report: dict[str, Any]) -> None:
        if not report.get("open_dependencies"):
            return
        print("Open dependencies:")
        for dep in report["open_dependencies"]:
            suffix = f" | {dep['title']}" if dep.get("title") else ""
            print(f"- {dep['id']} | {dep.get('status', '')}{suffix}")

    @staticmethod
    def _format_task_list(tasks: Any, repo_routes: Any) -> str:
        lines = [
            f"{task.id} | {task.status} | {task.current_node} | {task.title} "
            f"| host: {task.host or '-'} "
            f"{f'| owner: {task.owner} ' if task.owner else ''}"
            f"| depends_on: {','.join(task.depends_on) if task.depends_on else '-'}"
            for task in tasks
        ]
        lines.extend(
            f"{route.repo_id}:{route.task_id} | {route.status} | {route.title} | {route.task_path}"
            for route in repo_routes
        )
        return "\n".join(lines)

    @staticmethod
    def _format_artifact_list(payloads: list[dict[str, Any]], *, axis: str | None = None) -> str:
        lines: list[str] = []
        for payload in payloads:
            label = payload.get("title") or payload.get("name") or payload["id"]
            if axis:
                values = ",".join(payload.get("axis_values") or []) or "-"
                lines.append(f"{payload['id']} | {label} | {axis}:{values}")
            else:
                lines.append(f"{payload['id']} | {label}")
        return "\n".join(lines)

    @staticmethod
    def _format_task_detail(task: Any, gates: list[dict[str, Any]]) -> str:
        lines = [
            f"Task: {task.id}",
            f"Title: {task.title}",
            f"Status: {task.status}",
            f"Current node: {task.current_node}",
            f"Task type: {task.task_type}",
        ]
        lines.extend(OperationsCLI._task_detail_sections(task))
        if gates:
            lines.append("Lifecycle gates:")
            lines.extend(OperationsCLI._format_gate_lines(gates))
        return "\n".join(lines)

    @staticmethod
    def _append_detail_section(lines: list[str], heading: str, items: Any) -> None:
        if items:
            lines.append(heading)
            lines.extend(f"- {item}" for item in items)

    @staticmethod
    def _task_detail_sections(task: Any) -> list[str]:
        """The optional sections of a task detail, in their original print order."""
        lines: list[str] = []
        OperationsCLI._append_detail_section(lines, "Inherits from:", task.inherits_from)
        if task.from_drawer:
            lines.append(f"From drawer: {task.from_drawer}")
        OperationsCLI._append_detail_section(lines, "Pointers:", task.pointers)
        if getattr(task, "closeout_evidence", None):
            lines.append(f"Closeout evidence: {', '.join(task.closeout_evidence)}")
        OperationsCLI._append_detail_section(lines, "Effective pills:", task.effective_pills)
        OperationsCLI._append_detail_section(lines, "Effective atoms:", task.effective_atoms)
        if task.inherit_acceptance_context:
            lines.append("Effective validation:")
            lines.extend(f"- {item}" for item in task.effective_validation)
            lines.append(f"Effective done when: {task.effective_done_when}")
        return lines

    @staticmethod
    def _format_gate_lines(gates: list[dict[str, Any]]) -> list[str]:
        lines: list[str] = []
        for gate in gates:
            state = "open" if gate["holds"] else "closed"
            condition = gate["condition"] or "(none)"
            lines.append(f"- {gate['relation_type']} -> {gate['target']}: {state} [{condition}]")
            for hook in gate.get("hooks") or []:
                lines.append(f"  post-hook {hook['name']}: {' '.join(hook['run'])}")
            for finding in gate.get("findings") or []:
                lines.append(f"  blocked by: {finding_line(finding)}")
        return lines

    @staticmethod
    def _format_artifact_detail(subject: str, payload: dict[str, Any]) -> str:
        lines = [f"{subject.capitalize()}: {payload['id']}"]
        label = payload.get("title") or payload.get("name") or payload["id"]
        lines.append(f"Title: {label}")
        for key, value in payload.items():
            if key in {"id", "title", "current_node", "history", "tags", "cited_by"}:
                continue
            if isinstance(value, list):
                lines.append(f"{key}: {', '.join(str(item) for item in value)}")
            else:
                lines.append(f"{key}: {value}")
        if subject == "atom" and payload.get("cited_by"):
            lines.append("Cited by:")
            lines.extend(f"- {path}" for path in payload["cited_by"])
        return "\n".join(lines)
