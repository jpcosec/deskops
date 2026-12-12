# Agent Onboarding

This file is the first stop for agents working in this repository. It is a routing document, not the full operator manual.

## Startup Route

Read in this order before changing files:

1. `README.md` for repository purpose, install flow, and tool boundaries.
2. `docs/faq.md` for first-use CLI orientation.
3. `desk/tasks/Board.md` for active routing, board pills, and rituals.
4. The board-routed pills under `desk/contexts/` that match the task.
5. `desk/rituals/phase.md`, `desk/rituals/execution.md`, `desk/rituals/testing.md`, and `desk/rituals/closeout.md` for board/phase and task gates.
6. Relevant atoms under `desk/atoms/`, preferably found through `sldb find` or graph commands rather than raw scanning.

If the active board does not route a task, do not treat fixture-looking files in `desk/tasks/` as real work by default. Use `desk/drawer/tasks/Board.md` for deferred backlog; a drawer item becomes active work only when someone authors the task with `deskops add task --from-drawer <selector> ...`, declaring its closeout evidence (`--task-type` or `--evidence`).

## Skill Route

Load the global surface skill that matches the work before changing files. Workflow roles such as supervisor, executor, and tester are system-prompt concerns, not repo-local skills:

- `use-deskops` for `desk/` surfaces, tasks, drawer work, pills, rituals, the lifecycle graph, repo registry, and workflow operations.
- `use-sldb` for `StructuredNLDoc` models, reversible Markdown markers, `.sldb` stores, document tracking, model registration, rendering, extraction, field operations, or SLDB graph contracts, snapshots, nodes, edges, and provenance (`sldb.api.graph`, `deskops graph build`, `deskops graph missing`). The authoritative global Pi skill lives in the sibling `../sldb/.pi/skills/use-sldb/`.
- `use-specir` for diagram specs, Mermaid/projection outputs, and generated diagram surfaces under `docs/diagrams/`. The skill lives in the sibling specir repo at `../specir/skills/use-specir/SKILL.md`; `.opencode/skills/use-specir/SKILL.md` is only a remission to it.
- `customize-opencode` only for opencode configuration, `.opencode/` agents, skills, plugins, MCP servers, permissions, or `AGENTS.md`/opencode routing changes (global skill bundled with opencode, not repo-local).

For Pi in this repo, the tracked project skill is `deskops-task-lifecycle` at `.pi/skills/deskops-task-lifecycle/SKILL.md`, a sub-skill of `use-deskops`. `.pi/` is otherwise gitignored, so a local `use-deskops` copy under `.pi/skills/` may exist on one machine and be absent in a clean checkout; do not route to it as if it were versioned.

## Core Boundaries

- `deskops/` contains Python implementation code.
- `desk/` contains workflow document data: tasks, pills, rituals, atoms, inbox notes, drawer items, and the lifecycle graph (`desk/lifecycle/`).
- SLDB owns structured Markdown infrastructure, model contracts, reversible templates, stores, field queries, safe document edits, and graph contracts and runtime validation (`sldb.api.graph`).
- SpecIR owns diagram spec declaration and extraction and text-format export; SLDB owns the generic parts (syncing specs, notations, palettes and catalogs into a store, and serving).

The diagnostic (`desk/drawer/plans/deskops-plugin-de-sldb/diagnostico.md`) orders the work in three layers: core (núcleo), the workflow model itself — tasks, lifecycle, gates, and core views; operación y mantenimiento, keeping the desk healthy and coherent with the code — doctor, bootstrap/init, migrations, repo registry, tags, and graph checks; uso, thin surfaces over the first two — the CLI, dispatch/runtime adapters, and views. These are responsibilities, not package names: `deskops/` is not yet split into per-layer packages, so do not route to package paths that do not exist.

Docs are human-facing materializations of atoms, not the durable source of truth by themselves. When adding or changing a substantive rule in `docs/`, first capture it in one or more atoms under `desk/atoms/`, then make the doc reflect those atoms.

Do not add desk-local field documents to duplicate SLDB field behavior. If an expected SLDB path fails, capture the gap in the sibling `sldb` repo inbox first, then route an explicit desk task before building a deskops workaround.

## Working Rules

- Start with ambiguity review. If a task would require improvisation, record or resolve the ambiguity before implementation.
- New unrouted repo-local project work starts in `desk/drawer/tasks/`, not `desk/inbox/`. Reserve inbox for incoming notes, unclear external input, or cross-repo intake.
- Commit the drawer task creation before authoring the active task. Commit the authored task (`deskops add task --from-drawer ...`) before implementation.
- Keep one coherent deliverable per task.
- Treat active work as a dependency graph: tasks are atomic units, phases are the current horizontal layer of non-overlapping ready tasks, and the next phase does not begin until the current phase passes its closeout ritual.
- For active desk tasks, run the execution-ritual fresh-context subagent review before implementation. Each task should execute in its own fresh subagent context bundle: the task doc, routed instructions, bound pills, linked atoms, linked files, and validation targets. Use additional subagents for broad exploration when the task is non-trivial.
- Correction: pills are not 1:1 with tasks.
- Treat pills as reusable atomic truths, not one-to-one task artifacts.
- Bind relevant pills by checking `when`, `where`, and `how_not`, not just titles.
- Do not skip from implementation to closeout. Pass execution, testing, and closeout gates explicitly.
- Keep changes small and scoped. Do not clean unrelated dirty worktree changes.
- For mutating CLI exploration or UX testing, write to a disposable sandbox desk such as `.tmp/deskops-cli-test`, not the repo's real `desk/`, unless the task is intentionally changing the tracked desk.
- Every closed task ends with its own atomic commit, made by `deskops closeout commit` after `closeout verify` checks exactly the evidence the task declared at creation (printed as declared X; found Y). `closeout supersede` and `closeout retire` are the closes for a vanished subject or a pre-lifecycle resolution.
- When every task in a phase is closed, run the phase ritual: execute shared integration validation, reconcile pills, capture newly discovered work, and make the phase-closing commit before starting the next phase.

## Validation

Minimum validation for code changes:

```bash
pytest
```

For CLI changes, also run the affected command directly, for example:

```bash
python -m deskops --help
deskops faq
```

For graph or store work, prefer semantic checks:

```bash
sldb stores check --store .sldb
deskops graph missing
```

## Selected Source Documents

- `README.md`
- `docs/quickstart.md`
- `docs/operator-manual.md`
- `docs/faq.md`
- `docs/atoms.md`
- `docs/workflow-policy-reference.md`
- `docs/how-to-test-ux-cli.md`
- `.pi/skills/deskops-task-lifecycle/SKILL.md`
- `../sldb/.pi/skills/use-sldb/SKILL.md`
- `../specir/skills/use-specir/SKILL.md`
- `docs/agent-system-prompts/README.md`
- `.opencode/skills/use-deskops/SKILL.md` (parallel copy)
- `.opencode/skills/use-sldb/SKILL.md` (parallel copy)
- `.opencode/skills/use-specir/SKILL.md` (remission to the specir repo skill)
- `desk/tasks/Board.md`
- `desk/drawer/tasks/Board.md`
- `desk/rituals/phase.md`
- `desk/rituals/execution.md`
- `desk/rituals/testing.md`
- `desk/rituals/closeout.md`
- `desk/contexts/pill-001-task-closure-commit.md`
- `desk/contexts/pill-005-subagent-execution.md`
- `desk/contexts/pill-007-phase-gated-task-flow.md`
- `desk/atoms/workflow-model/atom-first-safe-action-follows-read-route.md`
- `desk/atoms/workflow-model/atom-clean-agents-start-from-minimum-workflow-set.md`
- `desk/atoms/workflow-model/atom-agents-read-by-decision-need.md`
- `desk/atoms/workflow-model/atom-agents-read-through-semantic-tools.md`
- `desk/atoms/workflow-model/atom-tasks-enable-zero-context-subagents.md`
- `desk/atoms/workflow-model/atom-clean-subagent-ambiguity-review.md`
- `desk/atoms/workflow-model/atom-phase-gates-prevent-agent-skipping.md`
- `desk/atoms/workflow-model/atom-docs-are-human-facing-atom-materializations.md`
- `desk/atoms/workflow-model/atom-cli-mutation-testing-uses-sandbox-desk-roots.md`
- `desk/atoms/atom-closeout-evidence-is-declared-at-task-creation-and-verified-exactly.md`

The end-to-end manual is `docs/operator-manual.md`; `docs/quickstart.md` is the shortest walkthrough.
