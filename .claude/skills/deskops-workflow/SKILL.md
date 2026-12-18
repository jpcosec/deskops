---
name: deskops-workflow
description: This skill should be used when a repository has a top-level desk/ directory, or when the user asks to "add a task", "check the board", "advance a task", "create a pill", "create an atom", "promote from the drawer", "create or update a diagram spec", "render a diagram", "validate a spec", "build the architecture catalog", "agregar tarea", "revisar el board", "avanzar tarea", "crear un pill", "crear un atom", "promover del drawer", "renderizar diagrama", "validar spec", or otherwise mentions deskops, specir, spec2viz, sldb, desk/, atoms, pills, routines, the desk board, or a diagram/spec YAML source. It forces use of the `deskops` and `specir` CLIs instead of hand-editing desk/ files or generated diagram outputs, and enforces following the spec -> atoms|diagrams -> tasks|pills -> code|documental-projection pipeline instead of ad hoc workflow habits.
---

# deskops + specir Workflow

> Where this skill lives: the deskops repo (`jpcosec/opsys`), `.claude/skills/deskops-workflow/`.
> `~/.claude/skills/deskops-workflow` is a symlink to that folder. Edit it in the repo and commit it there;
> see the deskops README, «Pi/project agent guidance».

`deskops` and `specir` are CLI-driven layers for structured project workflow and structured
diagrams. `deskops` sits on top of `sldb` (structured-Markdown document infrastructure) and owns
tasks, routines, pills, atoms, drawer, and board. `specir` (which replaces the retired spec2viz) owns diagrams the same way: a YAML
spec is the source of truth, and every rendered Mermaid/PlantUML/Vega/D2/HTML file is a generated
projection of it; a diagram is drawn and edited in `graph_ui`'s notation view, and rendered text or
static HTML/SVG is for inline use and export. Both CLIs are on PATH as `deskops` and `specir` — always run `--help` on an
unfamiliar subcommand instead of guessing flags.

## The pipeline this skill enforces

Work in a deskops-managed repo flows through one pipeline. Do not skip stages or substitute a
hand-written file for a stage's generated artifact:

1. **Spec** — a structured YAML source (a deskops artifact spec or a specir diagram spec).
   This is where intent and structure get declared first.
2. **Atoms | Diagrams** — durable knowledge units (`deskops atoms ...`) and rendered diagrams
   (`specir diagram render` / `specir catalog export`) derive from specs and decisions. Atoms
   answer exactly one 5W1H question each; diagrams are visual projections, never hand-authored
   Mermaid/PlantUML files maintained in parallel with a spec.
3. **Tasks | Pills** — routed, gated work (`deskops add task`, `deskops advance task`, the
   `desk/tasks/Board.md`) consumes atoms and diagrams as context. Pills (`deskops add pill`,
   `deskops bind pill`) carry transient, task/phase-bound knowledge needed to execute correctly.
4. **Code | Documental projection** — implementation closes with tests and a commit
   (`deskops closeout commit` when a run-dir exists). Generated docs/diagrams/materializations are
   projections of atoms and specs — if one is wrong, fix the atom/spec/renderer, never patch the
   generated file directly.

A pill that stabilizes into durable knowledge must graduate into an atom
(`deskops add atom`) instead of being left as a permanent pill. Work that is not yet ready to
execute belongs in the drawer or inbox. An inbox note that is work becomes a task with `deskops add task`, with references to the note
(in the `--from-yaml` YAML or later with `deskops edit task <id> references`), and then
`deskops message ack <note>`; if it is not work, just ack and the reason stays in the triage
report. `deskops promote inbox-to-drawer-task` deletes the source note and is not the path for notes
that are work. A drawer item never becomes a task directly — the drawer is
loose by design and a task is a fully authored, compiled bundle. Author the task in full with
`deskops add task ... --from-drawer <selector>`, which records `<path>@<sha>` in the task's own
`from_drawer` field and deletes a `desk/drawer/tasks/` item (a plan under `desk/drawer/plans/` is
kept); the item must be committed first, and `deskops origin <task>` reads it back from git.
Never jump straight to code.

## Hard rules

- **Orient before acting.** At the start of any non-trivial work in a repo with `desk/`, run
  `deskops doctor --root .` and `deskops list tasks --root .` (or read `desk/tasks/Board.md`)
  before inventing a plan. Routed work already tracked there takes priority over ad hoc scope.
- **Never hand-write or hand-edit modeled `desk/` artifacts** (tasks, pills, atoms, routines,
  boards, inbox notes, repositories, faq-docs, steps, conditions, operators, checklists, hooks,
  edges, rituals). Create them with `deskops add <kind> ...` and change one field at a time with
  `deskops edit <kind> <selector> <field> <value> --root .`. If the CLI cannot express something
  needed, log it with `deskops message send "<gap>" --kind unclear --root .` instead of bypassing the
  model with a raw file edit.
- **Never hand-edit a generated diagram.** `.mmd`, `.puml`, `.svg`, and generated `.html` catalog
  files are projections. Fix the YAML diagram spec (or the renderer, if the gap is systemic) and
  re-run `specir diagram render` / `specir catalog export`. Validate before rendering:
  `sldb notations validate <spec.yml>` (specir has no validate command).
- **Advance tasks through the CLI, not by editing status fields.** Use
  `deskops advance task <selector> --root .` and check what is next with
  `deskops next <selector> --root .` rather than manually flipping a task's phase/status text.
- **Bind context explicitly.** Attach a pill to a task with `deskops bind pill <task> <pill> --root .`
  instead of referencing it only in prose. Bind atoms to a task via `--atom` on `deskops add task`
  or a follow-up edit, so the task's context is queryable, not implicit.
- **Author tasks explicitly.** An inbox note that is work becomes a task with `deskops add task`,
  with references to the note, and then `deskops message ack <note>`; `deskops promote
  inbox-to-drawer-task` deletes the source note and is not that path. There is no
  drawer-to-task promotion: write the task
  yourself with `deskops add task --from-drawer <selector> --title ... --goal ... --scope ...
  --validation ...`; the drawer item is deleted and goes in the task's commit. Do not
  silently start implementing something that only exists as an inbox note, a drawer item, or a
  chat request.
- **Close code changes with tests and a commit.** Run the task's validation command, then commit.
  If a `runs/subagents/<run-dir>` exists for the task, prefer
  `deskops closeout commit --root . --task <task> --run-dir <dir> ...` over a plain `git commit`,
  since it stamps the commit with task/run trailers deskops can trace later. The evidence it demands
  is what the task declared at creation
  (`atom-closeout-evidence-is-declared-at-task-creation-and-verified-exactly`).
- **When work enters through a PR, close the task inside the PR.** Run `deskops closeout commit` on the
  PR branch after the code commit, so the deletion travels with the code. CI runs
  `deskops pr check --pr <N> --base origin/<branch>`: it rejects a PR that deletes a task without its
  closeout commit. After merging, `deskops reconcile` lists any task that entered unclosed.
- **Check consistency instead of assuming it.** Use `deskops doctor --root .` and
  `sldb stores check --store .sldb` when something looks inconsistent, before manually reconciling files by hand.
- **Desk-only changes go straight on the main checkout, never in a worktree**
  (`atom-la-guia-versionada-de-deskops-dice-que-los-cambios-solo-de-desk-van-en-el-checkout-principal`):
  sync the integration branch first, `git add` only the files deskops touched (never `git add -A`:
  other sessions may have uncommitted work there), commit with `[skip ci]` and push. Worktrees are
  for code changes that go through a PR; a worktree just to document a task is ceremony.
- **Bootstrap once per machine, init once per repo.** If `deskops`/`sldb` or a local `.sldb/`
  store are missing, run `deskops bootstrap` then `deskops init .` — do not scaffold `desk/`
  by copying files from another repo.

## Tests by level

- A child task of an aggregate (it inherits from the aggregate, or the aggregate lists it in its
  `depends_on`) validates with the smallest thing that covers it: its build and its own unit
  tests. Heavy checks (browser, e2e, screenshots, full `make check`, mutation, benchmarks) run
  once, in the aggregate's final test phase.
- Never copy the aggregate's Done When or Validation into its children. `deskops doctor` alerts
  when a child repeats them or validates with a heavy command (patterns in `desk/config.json`,
  key `heavy_validation`).
- An executor's brief comes from deskops, not from a coordinator's own template:
  `deskops dispatch prepare` writes it, and `deskops brief <task>` prints it without writing
  anything. A coordinator's notes never add tests the task does not list.

## Quick command map

| Intent | Command |
|---|---|
| Orient in a repo | `deskops doctor --root .`, `deskops --help` |
| See routed work | `deskops list tasks --root .`, `deskops show task <id> --root .` |
| Create a task | `deskops add task --root . --title ... --goal ... --scope ... --validation ...` |
| Advance a task | `deskops advance task <id> --root .` / `deskops next <id> --root .` |
| Create/bind a pill | `deskops add pill --root . --work <task-id or drawer plan> --exit <code|atom|delete> --what ... --why ... --when ... --where ... --how ... --how-not ...` then `deskops bind pill <task> <pill> --root .` |
| Create an atom | `deskops add atom --root . --five-wh-one-plus <what\|why\|how\|how_not\|when\|where\|for_whom> --answer ...` |
| Promote / author work | `deskops add task --root . --title ... --goal ... --scope ... --validation ... --from-yaml <file with references to the note>`, then `deskops message ack <note> --root .`; for a drawer item, `deskops add task --root . --from-drawer <selector> ...` (no drawer-to-task promotion; `promote inbox-to-drawer-task` deletes the note and is not the path for notes that are work) |
| Validate a diagram spec | `sldb notations validate <spec.yml>` |
| Render a diagram | `specir diagram render <spec.yml> --out <dir> [--renderer <renderer>]` |
| Export a diagram catalog | `specir catalog export --config <catalog.yml> --store <store> --out <dir>` |
| Close a task's code | run the task's validation, then `deskops closeout commit --root . --task <id> --run-dir <dir> ...` (or plain commit if no run-dir) |
| Check consistency | `deskops doctor --root .`, `sldb stores check --store .sldb` |

## Old `.sldb` layout

`deskops doctor` errors (no "Desk is healthy") and `deskops init` refuses when a repo has the
old layout: `.sldb/runtime/`, `.sldb/journal`, or `.sldb/core/` still tracked by git. Since
2026-12-07 `.sldb/core/` holds sldb's derived SQLite index: it is ignored by git and
`sldb stores build` regenerates it; only `.sldb/store.yaml` is versioned. Per repo: catch up
with the integration branch; run `sldb stores build --store <repo>/.sldb` to rebuild the old store;
`git rm -r --cached .sldb/core` if it is still tracked; `git add .gitignore .sldb/store.yaml`
(never `git add -A`); `deskops doctor --root .`; commit with `[skip ci]` and push; tell the
other sessions of the repo.

## Additional resources

- `references/deskops-cli.md` — the current `deskops` commands, one row each with its one-line
  description from `deskops --help`.
- `references/spec2viz-cli.md` — remission: spec2viz is retired; points to the specir repo's
  `skills/use-specir/SKILL.md` and its spec2viz → specir/sldb correspondence table.
- `references/vocabulary.md` — precise definitions of task/routine/phase/board, drawer/promotion,
  pill-vs-atom lifecycle, and closeout discipline, for when the mental model itself (not just a
  command) needs grounding.
