---
atoms:
- id: atom-closeout-evidence-is-declared-at-task-creation-and-verified-exactly
  role: documents
- id: atom-docs-are-human-facing-atom-materializations
  role: documents
- id: atom-deskops-owns-workflow-not-document-infrastructure
  role: documents
- id: atom-cli-should-match-spoken-workflow-language
  role: documents
- id: atom-inbox-is-coordination-intake
  role: documents
- id: atom-drawers-feed-tasks-through-promotion
  role: documents
- id: atom-available-tasks-are-board-routed-work
  role: documents
---
# deskops FAQ

Source atoms are declared in the YAML frontmatter.

This FAQ is the first-use orientation layer for `deskops`.

`deskops` is the workflow-domain layer that sits on top of `sldb`. It owns the operational workspace surfaces in `desk/`, including tasks, pills, rituals, inbox notes, deferred drawer work, and the repo registry helpers.

## How do I run the CLI correctly?

Átomo: `atom-todo-sustantivo-de-primer-nivel-del-cli-de-deskops-está-clasificado-una-sola-vez-en-su-gramática`

Use the installed console script `deskops ...`.

You can also run the module form `python -m deskops ...` from this repo checkout.

Do not run `bash deskops ...`. `deskops` is a CLI entrypoint, not a shell script.

Examples:

```bash
deskops --help
deskops faq
python -m deskops --help
```

## What does this repo provide today?

Átomo: `atom-la-forma-de-cada-artefacto-la-declara-su-modelo-y-el-registro-genera-add-edit-list-show`

deskops provides a spec-driven artifact pipeline: every artifact model, its fields and schema vocabulary (`id_pattern`, `status_default`, `tags`) live in the model classes under `deskops/core/models/`, and the `add`/`edit`/`list`/`show` grammar is generated from the artifact registry in `deskops/core/doc_access.py`. There is no `deskops/spec/` directory.

### Core CLI commands

Átomo: `atom-cli-is-thin-over-primitives-and-sldb`

- `deskops about` — short overview and first-use orientation
- `deskops bootstrap` — machine-level sldb and global-store setup
- `deskops init` — initialize a repo-local `.sldb/` plus `desk/`
- `deskops faq` — first-use help (this document)
- `deskops message` — send, list, read, and acknowledge cross-desk messages
- `deskops promote` — `inbox-to-drawer-task` deletes the source inbox note and is not the path for notes that are work (a note that is work becomes a task with `deskops add task` plus references to the note, then `deskops message ack`); drawer items become tasks only by authoring them with `deskops add task --from-drawer`
- `deskops bind pill` — bind a context pill to an active task through the modeled task surface
- `deskops graph` — build graph snapshots, inspect neighbors, check missing references, and write review-only reflection reports
- `deskops repo register` — canonical repository registration in the ecosystem desk registry, tracked through SLDB
- `deskops desk install` — scaffold a desk surface in a target repository (`desk migrate`, `desk update`, `desk replace` maintain it)
- `deskops doctor` — check the desk: errors that break it apart from alerts that only moved (`deskops status` is a deprecated alias)
- `deskops add`, `edit`, `list`, `show` — create, change one field of, list, and inspect modeled desk artifacts
- `deskops next`, `advance` — show the next valid action for a task, and move it through the lifecycle graph
- `deskops closeout` — verify a task's declared evidence and make its closing commit; also `supersede` and `retire`
- `deskops drawer`, `issue`, `retire` — manage deferred drawer entries, close and list issues, retire obsolete desk documents
- `deskops atoms` — atom namespaces, protoatoms, crossroads, the domain tree, validation and reorganization
- `deskops runtime`, `materialize`, `drift` — live Herdr agents and Scion templates, installed role prompts, and drift between them
- `deskops queue`, `dispatch`, `runs`, `test targeted`, `integrate`, `mcp install`, `view`, `config set`, `owner`, `tags migrate` — host queue and dispatch, run registry, targeted tests, integration, MCP installation, read-only views, local config, repo owner lookup, and tag migration

### Spec-driven artifact commands

Átomo: `atom-la-forma-de-cada-artefacto-la-declara-su-modelo-y-el-registro-genera-add-edit-list-show`

**Add artifacts** — `deskops add <artifact> [--flags...]`

Creates structured artifact docs from spec templates. Spec fields populate the artifact model's own fields; they do not create separate desk field-instance documents.

Supported artifact types (`add`; `edit`, `show` and plural `list` take the same subjects, plus `role` and `runtime-profile`):

| Subject | Description | Key flags |
|---|---|---|
| `task` | Actionable task, walked through the desk's lifecycle graph | `--title`, `--goal`, `--scope`, and `--task-type` or `--evidence` (one is required: it declares the closeout evidence) |
| `pill` | Reusable context document | `--title`, `--what`, `--why` |
| `ritual` | Repeatable procedure template | `--title`, `--purpose`, `--steps` |
| `board` | Task coordination surface | `--title`, `--scope`, `--purpose` |
| `atom` | Durable architectural concept | `--title`, `--five-wh-one-plus`, `--answer` |
| `materialization` | Projection of atoms into a code, test, doc, or board target | `--target-kind`, `--target-identity`, `--intent`, `--source-atoms` |
| `repository` | Local repository artifact doc; not canonical ecosystem registration | `--name`, `--path`, `--status` |
| `inbox-note` | Incoming project message | `--kind`, `--title`, `--body` |
| `faq-doc` | FAQ entry | (spec-defined flags) |
| `step` | Procedure step | `--title`, `--action`, `--outcome` |

**List artifacts** — `deskops list <artifacts>`

Lists all docs of a given type:

```
deskops list tasks
deskops list atoms
deskops list pills
deskops list inbox-notes
deskops list repositories
...
```

**Show artifacts** — `deskops show <artifact> <doc-id>`

Displays one artifact doc with its model fields:

```
deskops show atom atom-001
deskops show task task-021
deskops show repository repo-deskops
```

**Advance tasks** — `deskops advance task <task-id>`

Fires the next lifecycle transition for the task. The lifecycle is part of the desk's sldb graph: the states are the rituals `ritual-execution`, `ritual-testing` and `ritual-closeout`, and each transition is an sldb `RelationDoc` between two rituals with a `--where` condition on the task (`deskops init` and `deskops desk update --apply` write them under `desk/lifecycle/`). `advance` fires the first transition leaving the task's `current_node` whose condition holds, sets the status it declares, and stops with the blocked gate named when none holds. It stops at `ritual-closeout`: it never closes the task. A task closes only through `deskops closeout`: `closeout commit --task <task-id> --run-dir <runs/subagents/dir>` or `closeout commit --task <task-id> --no-run --reason <why>` for work that was done, `closeout supersede` when the task's subject no longer exists, and `closeout retire` for a task resolved before the ritual lifecycle (both take `--reason` and `--ref`, skip the evidence gates, and still make one closing commit). `deskops show task` lists those gates and whether each holds; `deskops next --diagram` draws the graph.

For a board-routed task, `closeout commit` runs `deskops closeout verify` first. The gate checks exactly the evidence the task declared in `closeout_evidence` when it was created (`--task-type` declares the type's evidence: `task.code` and `task.debug` declare `tests`, `commit`, `atom|materialization`; `task.docs` and `task.decision` declare `commit`, `document`; `task.external` declares `external`; `--evidence` only adds kinds to the type's) and prints `esta tarea declaró X; encontré Y` (declared X; found Y). `tests` needs an existing `.py` file under `tests/`, optionally with `::node` or in the `pytest <path>` form; `commit` a lowercase hex commit id that resolves to `HEAD` or an ancestor; `atom|materialization` is one gate with two ways to pass: an atom reference, or a link for every path in the task's `files` (a materialization/graph link to an atom, or a routed follow-up reference under `desk/tasks`, `desk/drawer/tasks`, or `desk/drawer/issues`), and it is exempt when the desk has no local atom documents (a missing, empty, or README-only atoms directory qualifies); `document` an existing document file in `references` or `files`; `external` an `http(s)` URL in `references`. Changed `.py` files in a task without declared `tests` print a visible alert but do not block. The commit reference must already exist when the gate runs, so point it at an earlier commit such as the task's authoring commit; the closing commit does not exist yet.

**Promote inbox notes** — `deskops promote inbox-to-drawer-task <selector>`

Moves a project-addressed message into the drawer as a loose, deferred candidate, and removes it from the inbox and from the store. It deletes the source note and is not the path for notes that are work: an inbox note that is work becomes a task with `deskops add task`, with references to the note (in the `--from-yaml` YAML or later with `deskops edit task <id> references`), and then `deskops message ack <note>`; if it is not work, just ack and the reason stays in the report.

```
deskops promote inbox-to-drawer-task <inbox-note-selector>
```

There is no promotion from the drawer to an active task. The drawer holds loosely shaped material; an active task is a fully authored task document routed by the board. A drawer item becomes active work only when someone authors the task explicitly. `--from-drawer` records the drawer file in the task's own `from_drawer` field, which later edits to `references` cannot overwrite; the drawer file itself is kept and cleaned up by hand. Like any task, its type declares its closeout evidence:

```
deskops add task --root . --from-drawer <drawer-selector> --task-type task.docs --title "..." --goal "..." --scope "..." --validation "..."
```

### Generated CLI surface

Átomo: `atom-la-forma-de-cada-artefacto-la-declara-su-modelo-y-el-registro-genera-add-edit-list-show`

The `add`, `edit`, `list`, and `show` subcommands for spec-driven artifacts are automatically generated from the artifact registry. When a new artifact type is added to `ARTIFACT_SUBJECTS` in `deskops/core/doc_access.py` (the registry that `deskops/operations/`, the facade package, re-exports), subcommands and `--flag` generation follow automatically. `deskops/operations.py` is not a module: the facade is the `deskops/operations/` package.

For repository registration, prefer `deskops repo register`. It is the canonical ecosystem registration path because it anchors the repository document in the configured SLDB store. `deskops add repository` only creates a local `desk/registry/repo-*.md` artifact through the generic spec-driven add path.

The models under `deskops.core.models` and the materializers under `deskops.core.materializers` are also importable from Python (both paths exist in the checkout).

Durable workflow guidance lives under `docs/`, including:

- `docs/quickstart.md`
- `docs/operator-manual.md`
- `docs/workflow-policy-reference.md`
- `docs/atoms.md`
- `docs/how-to-report.md`
- `docs/how-to-test-ux-cli.md`
- `docs/faq.md` (this file)

## What is the relationship between `deskops` and `sldb`?

Átomo: `atom-deskops-es-un-plugin-sobre-sldb-no-una-reimplementacion`

`sldb` is the infrastructure layer.

`deskops` is the workflow-domain layer built on top of that infrastructure. It depends on `sldb` for structured document contracts, validation, store resolution, and tracked-document operations.

## How do I install it for local use?

Átomo: `atom-deskops-es-un-paquete-sobre-sldb-api-y-no-importa-internos-de-sldb`

Install `deskops` from this repo checkout.

```bash
pip install -e .[dev]
```

If `sldb` is not already installed, keep the sibling checkout at `../sldb` and run:

```bash
deskops bootstrap
```

That bootstrap flow installs or repairs `sldb`, creates `~/.sldb` when needed, and registers the deskops model set there.

If you only need the runtime package instead of the dev extras, `pip install -e .` is enough.

## Do I need `--root .` when I am already in the repo?

Átomo: `atom-desk-test-root-precedence-is-explicit`

Usually no.

When you run `deskops` from the target repo root, the local desk is the implied default. Prefer the shorter local form in human-facing examples:

```bash
deskops list tasks
deskops show task task-fix-thing
deskops advance task task-fix-thing
```

Use `--root` when you are intentionally overriding the local default, for example in cross-repo commands, sandbox tests, scripts, or unusual working-directory setups.

## What should I run first in a repo?

Átomo: `atom-la-estructura-inicial-de-un-desk-se-declara-en-el-paquete-de-deskops-y-la-aplica-sldb`

Use `deskops init` from the target repo root.

```bash
deskops init .
```

This command ensures `sldb` is available, creates a local `.sldb/` store if it does not already exist, and scaffolds `desk/` if needed.

## Is a store required?

Átomo: `atom-en-deskops-el-store-de-sldb-se-versiona-entero-y-solo-la-caché-se-ignora`

Not for every command.

- `deskops faq` does not require a store.
- `deskops message` can write directly into a repo-local `desk/inbox/` without a store if you pass `--desk-root` or run it from the target project.
- `deskops bootstrap` creates or repairs the global `~/.sldb` store and registers the deskops models there.
- `deskops repo register` and any auto-tracking behavior depend on a resolvable `sldb` store.

If no store is available, commands that depend on registry lookup or tracked-document registration will fail until you provide `--store` or run them from the right project context.

## What is the `desk/` directory for?

Átomo: `atom-desk-workspaces-classify-as-absent-empty-legacy-or-current`

`desk/` is the operational workspace for the repo.

It holds active execution surfaces such as task docs, context pills, rituals, inbox notes, and deferred drawer work that should not become permanent documentation by default.

Durable knowledge should eventually land in code, tests, docs, or git history rather than staying only in `desk/`.

Each `desk/<folder>/` has one job (`deskops about` names them too; this list and `DESK_FOLDERS` in `deskops/core/about.py` are kept equal by a test):

- `desk/tasks/` — active task documents and the Board that routes them
- `desk/contexts/` — pills: reusable context documents
- `desk/rituals/` — the lifecycle rituals (phase, execution, testing, closeout) and ritual documents
- `desk/atoms/` — durable knowledge atoms (and protoatoms)
- `desk/roles/` — role documents that agents run under
- `desk/inbox/` — incoming cross-desk notes
- `desk/reviews/` — review receipts (preflight, bundle, evidence, owner)
- `desk/drawer/` — deferred, loosely shaped material — draft tasks, issues, questions — that is not active work yet
- `desk/runtimes/` — runtime profiles agents and reviewers launch with
- `desk/materializations/` — atom projections into a code, test, doc, or board target
- `desk/steps/` — procedure steps of the rituals
- `desk/registry/` — the registered repositories other desks reach this desk through
- `desk/faq/` — this desk's own FAQ documents
- `desk/lifecycle/` — the managed lifecycle graph: transition relations and activation/closeout rules
- `desk/hitl/` — ONLY material for the human (human-in-the-loop): notes addressed to the human to read or decide. It is the one folder no scaffold creates: a desk makes it when it has something for its human. The criterion is declared as data (`HITL_FOR_HUMAN_SUFFIXES` in `deskops/about.py`): only a top-level Markdown note is for the human. `deskops doctor` alerts — without moving or deleting anything — on any other entry there (a subdirectory used as an agent work tray, a `.json`/`.log` artifact); draft tasks belong in `desk/drawer/` and agent work evidence in `runs/`.

## How do I log an unclear point or suggestion?

Átomo: `atom-deskops-message-es-el-unico-comando-de-mensajeria-del-desk`

Use `deskops message send`.

Examples:

```bash
deskops message send "The install flow still leaves a partial scaffold when registration fails" --kind unclear
deskops message send "Add explicit install examples to the README" --kind suggestion --title "README install examples"
deskops message list
deskops message read readme-install-examples
```

Use `--kind unclear` for unresolved confusion, `--kind suggestion` for proposed improvements, and `--kind alert` for a system notice (aviso) to the desk, which the inbox view marks as an alert.

## How do I target another repo's desk?

Átomo: `atom-canonical-project-identity-resolves-through-a-shared-registry-resolver`

There are three main targeting modes:

- run inside the target repo so the default local `desk/` is used
- pass `--desk-root` with an explicit desk path
- pass `--to` to resolve a repository through the ecosystem registry, optionally with `--store`

If you use `--to`, the target repository must already be registered and discoverable from the chosen store context.

## How do I route sibling repo tasks without copying them?

Átomo: `atom-la-ficha-de-repo-del-registro-declara-owns-paths-y-owns-topics-y-deskops-owner-responde-el-dueno`

Register sibling repositories as local repository artifacts, then ask `list tasks` to include repo-routed boards:

```bash
deskops add repository --name "SLDB" --path ../sldb --description "Structured document infrastructure."
deskops list tasks --include-repos
```

`--include-repos` reads `desk/registry/repo-*.md`, resolves each registered repository path, opens that repo's `desk/tasks/Board.md`, and lists only the task files routed by that board. It does not copy sibling task files into the current repo and it does not require those task files to be tracked in SLDB.

This keeps the boundary clear: `deskops` is the workflow-domain layer, while SLDB remains the modeled Markdown/store layer. Cross-repo mutation, advancement, and closeout are separate operations, not copies of sibling task files.

## What does `repo register` do?

Átomo: `atom-repo-register-accepts-explicit-path-and-registry-errors-name-the-fix`

It writes a repository registration document into the ecosystem desk registry and tracks it through `sldb` when the `RepositoryDoc` model is registered.

This command is for cross-repo discovery inside the workflow ecosystem, not for generic package publishing.

## What does `desk install` do right now?

Átomo: `atom-desk-workspaces-classify-as-absent-empty-legacy-or-current`

It scaffolds a minimal repo-local `desk/` surface in a target repository.

The scaffold creates local `tasks/`, `contexts/`, `rituals/`, `inbox/`, `drawer/`, `atoms/`, and `roles/` directories plus `config.json` and starter files for the board, pills, rituals, and the drawer README. Tag namespaces are declared in the store (`.sldb/store.yaml`), which `desk install` does not create; `deskops init` declares the package namespaces there.

It does not create the `.sldb/` store or the lifecycle graph that `deskops advance` reads; run `deskops init` for that.

It does not auto-register the repository in an ecosystem registry. If you want cross-repo registry discovery, run `deskops repo register ...` as a separate step once the target repo is ready.

## What does `deskops bootstrap` do?

Átomo: `atom-deskops-es-un-plugin-sobre-sldb-no-una-reimplementacion`

It is the machine-level first-use repair command.

When `sldb` is missing, it installs or repairs it from the sibling `../sldb` checkout. It then initializes the global `~/.sldb` store if needed and registers the deskops model set there.

## What does `deskops init` do?

Átomo: `atom-la-estructura-inicial-de-un-desk-se-declara-en-el-paquete-de-deskops-y-la-aplica-sldb`

It is the repo-level first-use command.

It runs the bootstrap preflight, creates a local `.sldb/` store in the target repo if one does not already exist, and scaffolds `desk/` if it is missing.

## How do I organize atoms into folders by a tag namespace?

Átomo: `atom-atom-folder-axis-is-one-configurable-tag-namespace`

Set `atom_folder_axis` in `desk/config.json` to one registered tag namespace, for example `topic`:

```json
{ "atom_folder_axis": "topic" }
```

Behavior (see `desk/atoms/atom-atom-folder-axis-is-one-configurable-tag-namespace.md`):

- `deskops add atom` with one `topic:<value>` tag lands in `desk/atoms/<value>/`; dot-notation nests (`topic:mepu.licitaciones` → `desk/atoms/mepu/licitaciones/`).
- Atoms without an axis tag, and desks without the config, stay flat (fully backwards compatible).
- Multiple axis values on one atom are rejected with an explicit error.
- `deskops list atoms --axis-value <value>` filters by the axis value; the axis value is shown in list output.
- `deskops atoms reorganize [--dry-run]` idempotently moves existing atoms into their axis folders and retargets tracked paths in the `.sldb` store.

## Where is the rule for X?

Átomo: `atom-docs-configuration-md-explica-que-es-configuracion-en-deskops-y-como-se-declara-un-tipo-de-tarea`

Configuration is documents. When a task of type T may start is `desk/lifecycle/rule-activation-<T>.md`; what it needs to close is `desk/lifecycle/rule-closeout-<T>.md`; what a transition does to the task is the `attributes` of the `desk/lifecycle/<node>-<verb>.md` relation. `sldb rules explain <rule> <Model>:<id> --store .sldb --pythonpath desk` says whether a rule holds on a task, and `deskops next <task> --root .` says why a task does not advance. The full map is in `docs/configuration.md`.

## How do I add a task type?

Átomo: `atom-docs-configuration-md-explica-que-es-configuracion-en-deskops-y-como-se-declara-un-tipo-de-tarea`

Write a `TaskDoc` subclass in `desk/models/<file>.py` that fixes `task_type`, write its `RuleDoc` as `desk/lifecycle/rule-activation-<type>.md`, and run `deskops desk update --apply --root .`. Then `deskops add task --task-type <type>` creates tasks of the new type and `deskops advance task` applies your rule. The tested recipe, with the view recipe, is in `docs/configuration.md`.

## How do I validate changes in this repo?

Átomo: `atom-cli-mutation-testing-uses-sandbox-desk-roots`

Run the test suite from the repo root.

```bash
pytest
```

For CLI work, also run the relevant command directly, for example:

```bash
python -m deskops --help
deskops faq
```
