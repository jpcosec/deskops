"""``deskops runtime`` handler: templates, supervision, workers and Herdr init for agent runtimes."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from deskops.core.config import DeskConfig
from deskops.operations import (
    DeskopsOperations,
    HerdrClient,
    HerdrProvider,
    SuperviseOutcome,
    ensure_herdr_server,
    group_agents_by_workspace,
    initialize_desk,
    run_supervise_loop,
)
from deskops.surfaces.cli.render import render, render_error


class RuntimeCLI:
    def run(self, args: Any) -> int:
        root = Path(args.root).resolve()
        executable = getattr(args, "herdr", "herdr")
        try:
            handler = {
                "template": lambda: self._template(args, root),
                "supervise": lambda: self._supervise(args, executable),
                "workers": lambda: self._workers(args, executable),
                "init": lambda: self._init(args, root, executable),
                "status": lambda: self._workspace_command(args, root, executable),
                "attach": lambda: self._workspace_command(args, root, executable),
                "stop": lambda: self._workspace_command(args, root, executable),
            }.get(args.runtime_command, lambda: self._workspace_command(args, root, executable))
            return handler()
        except (ValueError, RuntimeError) as exc:
            return render_error(
                str(exc),
                getattr(args, "format", "text"),
                type_name=type(exc).__name__,
                text=f"Error: {exc}",
            )

    @staticmethod
    def _init(args: Any, root: Path, executable: str) -> int:
        """``runtime init``: start Herdr and create the desk's Space if it is new."""
        ensure_herdr_server(executable)
        info, handle = initialize_desk(
            root,
            agents=args.agents,
            executable=executable,
            task_count=lambda: len(DeskopsOperations(root).list_tasks()),
        )
        if handle is None:
            print(f"Herdr Space already exists: {info.identity}")
        else:
            print(f"DeskOps identity: {info.identity}; tasks discovered: {info.task_count}")
            print(f"Created Herdr Space: {handle.workspace_id} ({info.identity})")
            print(f"Panes: {handle.panes}")
            if handle.agents:
                print(f"Agents: {handle.agents}")
        return 0

    def _workspace_command(self, args: Any, root: Path, executable: str) -> int:
        """``status``/``attach``/``stop`` over the Herdr Space matching this desk's identity."""
        client = HerdrClient(executable)
        identity = DeskConfig.load(root / "desk").project_identity
        workspaces = client.call("workspace", "list").get("result", {}).get("workspaces", [])
        matches = [item for item in workspaces if isinstance(item, dict) and item.get("label") == identity]
        if args.runtime_command == "status":
            return self._report_workspace_status(matches, identity)
        if not matches:
            print(f"No Herdr Space found for {identity}")
            return 1
        return self._act_on_workspace(args.runtime_command, client, matches[0]["workspace_id"], identity)

    @staticmethod
    def _report_workspace_status(matches: list[dict[str, Any]], identity: str) -> int:
        for workspace in matches:
            print(
                f"{workspace.get('workspace_id')} | {workspace.get('label')} | panes={workspace.get('pane_count')}"
            )
        if not matches:
            print(f"No Herdr Space found for {identity}")
        return 0

    @staticmethod
    def _act_on_workspace(command: str, client: Any, workspace_id: str, identity: str) -> int:
        """Focus (``attach``) or close (``stop``) the matched Space; anything else is a no-op."""
        action = {"attach": ("focus", "Focused"), "stop": ("close", "Closed")}.get(command)
        if action is None:
            return 1
        verb, past = action
        client.call("workspace", verb, workspace_id)
        print(f"{past} Herdr Space: {workspace_id} ({identity})")
        return 0

    def _template(self, args: Any, root: Path) -> int:
        """Write a Scion template for one role; optionally record the dispatch as a RunDoc.

        Never calls ``scion``: launching (``scion start <agent> "<task>"
        --type <template>``) stays a deliberate gesture of the supervisor.
        """
        from deskops.operations import (
            DEFAULT_EXECUTOR_ROLE,
            DEFAULT_TESTER_ROLE,
            ENV_CONFIG_FILE,
            load_scion_context,
            materialize_scion_template,
            record_scion_run,
        )

        out_dir = Path(args.out).expanduser().resolve() if getattr(args, "out", None) else None
        task_id = getattr(args, "task", None)
        agent = getattr(args, "agent", None)
        if bool(task_id) != bool(agent):
            raise ValueError("--task and --agent go together: the RunDoc needs both the task and the Scion agent slug")
        context_file = getattr(args, "context_file", None)
        context = load_scion_context(Path(context_file).expanduser()) if context_file else None
        target = materialize_scion_template(
            root,
            args.role_id,
            harness=getattr(args, "harness", None),
            out_dir=out_dir,
            model_alias=getattr(args, "model_alias", None),
            task_repo=getattr(args, "task_repo", None),
            mode=getattr(args, "mode", None),
            context=context,
            harness_auth=getattr(args, "harness_auth", None),
            executor_role=getattr(args, "executor_role", None) or DEFAULT_EXECUTOR_ROLE,
            tester_role=getattr(args, "tester_role", None) or DEFAULT_TESTER_ROLE,
        )
        print(f"Scion template: {target}")
        for name in ("scion-agent.yaml", "system-prompt.md", "agents.md", ENV_CONFIG_FILE):
            if (target / name).is_file():
                print(f"  {name}")
        if task_id and agent:
            harness = getattr(args, "harness", None) or ""
            # Roles live in the deskops desk; the task may live in another repo's
            # desk. The RunDoc belongs next to the task.
            task_root = Path(args.task_root).expanduser().resolve() if getattr(args, "task_root", None) else root
            run_path = record_scion_run(
                task_root,
                task_id=task_id,
                role_id=args.role_id,
                kind=harness or "scion",
                agent_slug=agent,
                run_dir=getattr(args, "run_dir", None),
            )
            print(f"RunDoc: {run_path.relative_to(task_root)} (in {task_root})")
        config = f" --config {target / ENV_CONFIG_FILE}" if (target / ENV_CONFIG_FILE).is_file() else ""
        print(f'Next: scion start {agent or "<agent>"} "<task>" --type {target.name}{config}')
        return 0

    def _supervise(self, args: Any, executable: str) -> int:
        """Block on one agent, reporting blocked/done settles as they happen.

        Never answers a blocked agent's prompt (only notifies and reports —
        a human decides) and never advances desk state on done (only
        captures and reports). Both are the explicit anti-patterns this
        command exists to avoid; see
        desk/roles/deskops-supervisor.md and
        desk/drawer/features/feature-herdr-supervised-execution-runtime.md.
        """
        provider = HerdrProvider(HerdrClient(executable))
        agent_id = args.agent
        max_iterations = getattr(args, "max_iterations", None)
        read_lines = getattr(args, "read_lines", 200)

        def on_blocked(outcome: SuperviseOutcome) -> None:
            excerpt_tail = "\n".join(outcome.excerpt.strip().splitlines()[-20:])
            print(f"[blocked] {outcome.agent_id} is waiting on input. Recent output:\n{excerpt_tail}")
            try:
                provider.notify(
                    f"{outcome.agent_id} blocked",
                    body="Waiting on input; not answering automatically.",
                )
            except Exception as exc:  # noqa: BLE001 - notification failure must not crash supervision
                print(f"(notification failed: {exc})")

        def on_done(outcome: SuperviseOutcome) -> None:
            excerpt_tail = "\n".join(outcome.excerpt.strip().splitlines()[-20:])
            print(f"[done] {outcome.agent_id} settled. Recent output:\n{excerpt_tail}")
            print(f"[done] {outcome.agent_id} did not advance any task; review and run `deskops advance` yourself.")

        outcomes = run_supervise_loop(
            provider,
            agent_id,
            max_iterations=max_iterations,
            read_lines=read_lines,
            timeout_ms=getattr(args, "timeout_ms", None),
            on_blocked=on_blocked,
            on_done=on_done,
        )
        if outcomes and outcomes[-1].status in {"timeout", "unknown"}:
            print(f"[{outcomes[-1].status}] stopped supervising {agent_id}.")
            return 1
        return 0

    def _workers(self, args: Any, executable: str) -> int:
        """List live Herdr agents machine-wide, grouped by workspace.

        Joins ``herdr agent list`` with ``herdr workspace list`` so each
        space shows its readable label and Herdr's own ordering by workspace
        number. Agents whose workspace is unknown to Herdr are kept in a
        trailing group rather than dropped.
        """
        provider = HerdrProvider(HerdrClient(executable))
        agents = provider.list_agents()
        spaces = group_agents_by_workspace(agents, provider.list_workspaces())
        payload = {
            "workers": [self._project_agent(agent) for agent in agents],
            "spaces": [
                {
                    "workspace": space["workspace"],
                    "label": space["label"],
                    "number": space["number"],
                    "status": space["status"],
                    "workers": [self._project_agent(agent) for agent in space["workers"]],
                }
                for space in spaces
            ],
        }
        return render(payload, getattr(args, "format", "text"), lambda _data: self._format_workers(agents, spaces))

    @staticmethod
    def _format_workers(agents: list[dict[str, Any]], spaces: list[dict[str, Any]]) -> str:
        if not agents:
            return "No live Herdr agents."
        lines: list[str] = []
        for space in spaces:
            lines.append(f"{space['workspace'] or '-'}  {space['label'] or '-'}  ({len(space['workers'])} workers)")
            for agent in space["workers"]:
                lines.append(
                    f"  {agent.get('pane_id', '')} | {agent.get('agent', '')} | {agent.get('name') or '-'} | "
                    f"{agent.get('agent_status', '')} | {agent.get('cwd') or ''}"
                )
        return "\n".join(lines)

    @staticmethod
    def _project_agent(agent: dict[str, Any]) -> dict[str, Any]:
        """Project one raw Herdr agent onto the stable public worker shape."""
        return {
            "pane": agent.get("pane_id"),
            "kind": agent.get("agent"),
            "name": agent.get("name"),
            "status": agent.get("agent_status"),
            "cwd": agent.get("cwd"),
            "title": agent.get("terminal_title_stripped"),
            "workspace": agent.get("workspace_id"),
            "seq": agent.get("state_change_seq"),
            "focused": agent.get("focused"),
        }
