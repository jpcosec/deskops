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
    def run(self, args: Any) -> int:  # noqa: C901  funcion legada compleja
        root = Path(getattr(args, "root", ".")).resolve()
        operations = DeskopsOperations(root)

        if args.command == "add" and args.subject == "task":
            payload = parse_task_input(args)
            requested_type = str(payload.get("task_type") or "").strip()
            registry = operations.registered_task_types()
            if requested_type:
                if requested_type not in registry:
                    print(
                        f"Error: '{requested_type}' is not a registered task type. "
                        f"Registered types: {', '.join(sorted(registry))}."
                    )
                    return 1
                task_type = requested_type
            else:
                task_type = "task.code"
                print("Note: no --task-type given; defaulting to task.code.")
            payload["task_type"] = task_type

            type_model = registry[task_type]
            type_evidence = list(closeout_evidence_kinds(type_model) or ())
            try:
                declared = normalize_declared_evidence(payload.get("closeout_evidence"))
            except CloseoutEvidenceError as exc:
                print(f"Error: {exc}")
                return 1
            if declared:
                floor = [kind for kind in type_evidence if kind in CLOSEOUT_EVIDENCE_VOCABULARY]
                missing = [kind for kind in floor if kind not in declared]
                if missing:
                    print(
                        f"Error: --evidence removes closeout evidence the task type requires: "
                        f"{', '.join(missing)}. The type's evidence is a floor; add those kinds or drop --evidence."
                    )
                    return 1
                payload["closeout_evidence"] = order_evidence_kinds([*type_evidence, *declared])
            else:
                payload["closeout_evidence"] = []

            drawer_selector = getattr(args, "from_drawer", None)
            if not drawer_selector:
                raw_drawer = payload.get("from_drawer")
                drawer_selector = str(raw_drawer) if raw_drawer else None
            drawer_source = None
            if drawer_selector:
                try:
                    drawer_source = operations.resolve_drawer_source(drawer_selector)
                except (FileNotFoundError, ValueError) as exc:
                    print(f"Error: {exc}")
                    return 1
                payload = operations.attach_drawer_source(payload, drawer_source)
            bundle = operations.create_task_bundle(payload)
            print(f"Created task bundle {bundle.task_id}")
            print(f"Task: {bundle.task_path}")
            if task_type != EXTERNAL_TASK_TYPE:
                for repo_id in foreign_repositories(root, payload.get("files")):
                    print(task_warning(bundle.task_id, repo_id))
            if drawer_source is not None:
                print(f"From drawer: {drawer_source} (kept; remove it by hand once the task supersedes it)")
            return 0

        artifact_subjects = {meta["subject"]: artifact_id for artifact_id, meta in ARTIFACT_SUBJECTS.items()}
        if args.command == "add" and args.subject in artifact_subjects:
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

        if args.command == "edit":
            try:
                record = operations.edit_artifact_field(args.subject, args.selector, args.field, args.value)
            except (FileNotFoundError, ValueError) as exc:
                print(f"Error: {exc}")
                return 1
            print(f"Updated {record.kind} {record.doc_id} field {args.field.replace('-', '_')}")
            print(f"Path: {record.path}")
            return 0

        if args.command == "bind" and args.subject == "pill":
            try:
                record, pill_id, changed = operations.bind_pill_to_task(args.task, args.pill)
            except (FileNotFoundError, ValueError) as exc:
                print(f"Error: {exc}")
                return 1
            verb = "Bound" if changed else "Already bound"
            print(f"{verb} pill {pill_id} to task {record.doc_id}")
            print(f"Path: {record.path}")
            return 0

        if args.command == "next":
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

        if args.command == "list" and args.subject == "tasks":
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

        if args.command == "show" and args.subject == "task":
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

        show_artifacts = {meta["subject"]: artifact_id for artifact_id, meta in ARTIFACT_SUBJECTS.items()}
        if args.command == "show" and args.subject in show_artifacts:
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

        if args.command == "advance" and args.subject == "task":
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

        return 1

    def _print_next_action_report(self, report: dict[str, Any], *, why: bool = False) -> None:  # noqa: C901  legada
        kind = report.get("kind")
        if kind == "no_board_task":
            print("Next:")
            print(f"No active task is routed by {report['board']}.")
            print("Suggested commands:")
            for command in report["suggested_commands"]:
                print(command)
            return
        if kind == "multiple_board_tasks":
            print("Next:")
            print(f"Multiple active tasks are routed by {report['board']}; pass a task selector.")
            print("Routed tasks:")
            for task in report["tasks"]:
                owner = f" | owner: {task['owner']}" if task.get("owner") else ""
                print(f"- {task['id']} | {task['status']} | {task['title']} | host: {task.get('host') or '-'}{owner}")
            print("Suggested commands:")
            for command in report["suggested_commands"]:
                print(command)
            return
        print(f"Task: {report['task']['id']}")
        print(f"Title: {report['task']['title']}")
        print(f"Status: {report['task']['status']}")
        print(f"Current node: {report['task']['current_node']}")
        if report["task"].get("task_type"):
            print(f"Task type: {report['task']['task_type']}")
        if report["task"].get("host"):
            print(f"Host: {report['task']['host']}")
        if report["task"].get("owner"):
            print(f"Owner: {report['task']['owner']}")
        if report["task"].get("inherits_from"):
            print("Inherits from:")
            for item in report["task"]["inherits_from"]:
                print(f"- {item}")
        print(f"Phase: {report['phase']}")
        if report.get("ritual"):
            print("Required ritual:")
            print(f"- {report['ritual']}")
        if report.get("pills"):
            print("Required pills:")
            for pill in report["pills"]:
                print(f"- {pill}")
        if why:
            print("Why:")
            for item in report.get("why") or []:
                print(f"- {item}")
        print("Next actions:")
        for index, action in enumerate(report["next_actions"], start=1):
            print(f"{index}. {action}")
        if report.get("advance_when"):
            print("Advance when:")
            for item in report["advance_when"]:
                print(f"- {item}")
        if report.get("hooks"):
            print("Post-hooks:")
            for relation_type, hooks in report["hooks"].items():
                print(f"- {relation_type}:")
                for hook in hooks:
                    print(f"  - {hook['name']}: {' '.join(hook['run'])}")
        if report.get("open_dependencies"):
            print("Open dependencies:")
            for dep in report["open_dependencies"]:
                if dep.get("title"):
                    print(f"- {dep['id']} | {dep.get('status', '')} | {dep['title']}")
                else:
                    print(f"- {dep['id']} | {dep.get('status', '')}")
        if report.get("findings"):
            print("Blocked by:")
            for finding in report["findings"]:
                print(f"- {finding_line(finding)}")
        print("Sources:")
        for label, path in report["sources"].items():
            print(f"- {label}: {path}")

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
    def _format_task_detail(task: Any, gates: list[dict[str, Any]]) -> str:  # noqa: C901  funcion legada compleja
        lines = [
            f"Task: {task.id}",
            f"Title: {task.title}",
            f"Status: {task.status}",
            f"Current node: {task.current_node}",
            f"Task type: {task.task_type}",
        ]
        if task.inherits_from:
            lines.append("Inherits from:")
            lines.extend(f"- {item}" for item in task.inherits_from)
        if task.from_drawer:
            lines.append(f"From drawer: {task.from_drawer}")
        if task.pointers:
            lines.append("Pointers:")
            lines.extend(f"- {item}" for item in task.pointers)
        if getattr(task, "closeout_evidence", None):
            lines.append(f"Closeout evidence: {', '.join(task.closeout_evidence)}")
        if task.effective_pills:
            lines.append("Effective pills:")
            lines.extend(f"- {item}" for item in task.effective_pills)
        if task.effective_atoms:
            lines.append("Effective atoms:")
            lines.extend(f"- {item}" for item in task.effective_atoms)
        if task.inherit_acceptance_context:
            lines.append("Effective validation:")
            lines.extend(f"- {item}" for item in task.effective_validation)
            lines.append(f"Effective done when: {task.effective_done_when}")
        if gates:
            lines.append("Lifecycle gates:")
            for gate in gates:
                state = "open" if gate["holds"] else "closed"
                condition = gate["condition"] or "(none)"
                lines.append(f"- {gate['relation_type']} -> {gate['target']}: {state} [{condition}]")
                for hook in gate.get("hooks") or []:
                    lines.append(f"  post-hook {hook['name']}: {' '.join(hook['run'])}")
                for finding in gate.get("findings") or []:
                    lines.append(f"  blocked by: {finding_line(finding)}")
        return "\n".join(lines)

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
