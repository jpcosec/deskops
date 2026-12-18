# deskops Operator Manual

This manual is the end-to-end operational playbook for `deskops`.

It is written for two audiences:

- people who operate a desk by hand
- agents that follow documented commands instead of reconstructing behavior from source

The examples are executable. Every fenced block marked `bash runnable` is
extracted, in document order, by `tests/arquitectura/test_operator_manual.py`. The test runs
the blocks in a throwaway git repository under `pytest`'s `tmp_path`, with an
isolated `HOME`, so the manual cannot drift from the real CLI.

Blocks marked `bash` are illustrative only. They show expected failures,
destructive alternatives, cross-repo targeting, or commands that need an
external runtime such as Herdr.

For the first, shortest walkthrough, read `docs/quickstart.md`. For the CLI's
command list, run `deskops --help`. This manual does not re-document
SLDB; it only covers the deskops workflow surface built on top of SLDB.

To find where a rule, model or view lives, or to declare a new task type or view, read
`docs/configuration.md` (its recipes are executed by `tests/test_docs_recipes.py`).

## Runnables convention

Átomo: `atom-los-bloques-bash-runnable-del-manual-del-operador-se-ejecutan-en-orden-contra-el-cli-real`

The runnable walkthrough assumes:

- the current directory is an empty git repository with at least one commit
- `deskops` resolves to this checkout (`tests/arquitectura/test_operator_manual.py` supplies
  a shim so the examples stay spelled `deskops ...`)
- no real `~/.sldb` or user desk is touched

Run one block at a time, or let the test run all blocks in order. State created
by one block is visible to later blocks.

## Machine and repository setup

Átomo: `atom-las-capas-de-deskops-son-nucleo-operacion-y-mantenimiento-y-uso-en-paquetes-separados`

### Help and bootstrap

Átomo: `atom-deskops-es-un-plugin-sobre-sldb-no-una-reimplementacion`

`deskops bootstrap` is the machine-level repair path. It verifies that SLDB is
importable, installs it from the sibling checkout only when needed, creates the
global `~/.sldb` store, and registers the deskops model set there.

```bash runnable
deskops --help
deskops bootstrap
```

### Initialize the repository

Átomo: `atom-la-estructura-inicial-de-un-desk-se-declara-en-el-paquete-de-deskops-y-la-aplica-sldb`

`deskops init` runs the bootstrap preflight, creates a local `.sldb/` store,
scaffolds `desk/`, and writes the lifecycle graph under `desk/lifecycle/`.

```bash runnable
deskops init .
```

### Orient yourself

Átomo: `atom-cli-should-match-spoken-workflow-language`

```bash runnable
deskops --help
deskops doctor
```

`deskops --help` lists the commands; `deskops <command> --help` shows the flags
of one.

### Check desk health

Átomo: `atom-desk-health-is-measured-by-cli-diagnostics`

`deskops doctor` reports desk shape, store registration, tracking, and model
validity. `deskops status` is a deprecated alias for the same command.

```bash runnable
deskops doctor --root .
deskops status --root .
```

The report has two parts. **Errors** mean the desk is broken: missing structure,
a tracked document that is gone, a document its model cannot read, an unregistered
model, a store that cannot be read. They make `doctor` exit 1. **Alerts** mean the
store moved under an expected change: a document edited, moved or added by hand, a
model contract that changed. Nothing is broken; register them with
`deskops desk update --apply`. Alerts alone exit 0, and they are always printed.

A task its model rejects (its `status`, `current_node` and `history` are not a state
the lifecycle can produce) is an error of its own, one line per task with the file and
the validator's text, read from the task's frontmatter, while doctor still runs the other
checks (structure, store, models). `sldb stores check` names such a document as
`store/doc-invalid` and goes on; doctor reads that finding too, for a tracked document
under another model, and does not repeat a task its frontmatter listing already named.
A task the legacy migration decides says
`Migrate it with deskops desk update --apply`; any other one says what its owner can
do (`decide its state: deskops closeout supersede --task <id> --reason ... --ref ...`).

`doctor` also compares the desk's managed seeds (the lifecycle graph and its rules
under `desk/lifecycle/`) with the ones the installed deskops ships, by the same
comparison `deskops desk update --apply` makes before rewriting them. Each copy
that differs is one finding, naming the top-level frontmatter fields that differ
(`body` when only the text below the frontmatter does; the `sldb:` write
provenance is named only when nothing else differs):

```text
lifecycle seed out of date: desk/lifecycle/execution-task_hands_to_testing.md differs from the shipped seed (attributes). Fix: deskops desk update --apply
```

It is an **error** when a lifecycle edge's transition fields differ (`source_id`,
`target_id`, `relation_type`, `condition`, `attributes`): `deskops advance` refuses
that edge. Any other difference (a rule, the body or notes of a seed) is an
**alert**. A desk seeded before CC31 has `attributes: {}` on its edges and shows
up here; `deskops desk update --apply` restores the managed seeds.

`doctor` raises one **alert** per absolute path (`/home/...`, `/mnt/...`) in the
frontmatter of a desk document: a path written on one machine does not exist on
another. It never changes the exit code. The store already knows where the
neighbouring repositories are (`.sldb/store.yaml` `links`, read through sldb, plus the
registry entries whose path is relative; the root of a neighbour is the parent of its
linked `.sldb`), so the alert says what the path becomes:

```text
Absolute path: desk/registry/repo-sldb.md path: /home/jp/proyectos/SLDB_1/sldb (becomes ../sldb; fix: deskops doctor --repair)
```

`--repair` rewrites those that resolve, through the desk's sldb transaction: the
`path` of a registry entry becomes a path relative to the repository root, and each
absolute entry of a task's `files` and `references` becomes `<repo-id>:<path>`, the
form `closeout resolved-by` accepts (a path of this repository becomes relative to its
root, without prefix). A path that exists here is placed by the root it falls under; a
path that does not exist (another machine) is placed only when what follows the
ecosystem folder (`SLDB_1`) names one neighbour without ambiguity. Anything else stays
an alert with its reason (no ecosystem folder, no neighbour, ambiguous, no registry
entry for that root, a field other than registry `path`, `files` and `references`).

`--repair` otherwise acts on errors only (it scaffolds structure and registers models). Use it
when you understand the reported errors:

```bash
deskops doctor --root . --repair
```

### Inspect the lifecycle graph

Átomo: `atom-las-transiciones-del-ciclo-de-vida-de-una-tarea-son-aristas-con-efectos-declarados`

`deskops flow` renders the desk lifecycle as BPMN 2.0 XML, drawn by specIR, with
the open tasks per ritual. The states are ritual docs and the transitions are sldb
relation docs.

```bash runnable
deskops flow --root .
```

The edges include their conditions:

- `task_hands_to_testing` moves a task from the execution ritual into the testing ritual.
- `task_hands_to_closeout` requires a non-empty `validation` field.
- `task_completes` requires `status = 'ready_for_closeout'` (written by `task_hands_to_closeout`) and verified
  closeout evidence.

## Repository identity and the ecosystem registry

Átomo: `atom-canonical-project-identity-resolves-through-a-shared-registry-resolver`

`deskops repo whoami` prints the repository's configured project identity.
`deskops repo register` writes a canonical `RepositoryDoc` into the registry and
tracks it in SLDB.

Register the current repository before sending messages. Message delivery
requires the current repository to resolve through the registry when any
registry entries exist.

```bash runnable
identity="$(deskops repo whoami --root .)"
deskops repo register "$identity" . --root .
deskops repo whoami --root .
```

Cross-repo targeting uses the registered repository id:

```bash
deskops message send "Need a follow-up" --to sibling-desk --title "Follow-up"
```

## Desk scaffold, migration, and repair

Átomo: `atom-desk-workspaces-classify-as-absent-empty-legacy-or-current`

`deskops desk install` scaffolds only the desk folders and starter docs. It does
not create a store, register a repository, or write the lifecycle graph.

```bash runnable
mkdir -p ../sibling
deskops desk install ../sibling
deskops init ../sibling
deskops desk update --root ../sibling --apply
```

- `desk install <path>` creates `tasks/`, `contexts/`, `rituals/`, `atoms/`,
  `roles/`, `inbox/`, `drawer/`, the starter boards/pills/rituals, and
  `desk/config.json`.
- `desk migrate` adopts a legacy or partial desk non-destructively. It reports
  what it adopted, preserved, or left for manual conversion.
- `desk update` is a dry run by default. Add `--apply` to create a missing
  store, register missing models, and write the lifecycle graph.
- `deskops init` and `desk update --apply` install sldb's git merge driver for
  the desk store (`.gitattributes` lines plus `merge.sldb.*` in the repo config)
  when the desk is a git repo, so `doctor` does not show
  `stores/merge_driver_missing`. It is idempotent, does nothing outside git or
  with an sldb that lacks `install_merge_driver`, and a git failure is a
  warning on stderr.
- `desk update` also migrates the tasks a desk migrated before CC31 left in a
  state no transition produces: an empty history with a terminal or drawer
  status at a node. The dry run lists them as `Legacy task states to migrate`;
  `--apply` writes them first, one line per changed field
  (`desk/tasks/<task>.md: history [] -> [superseded]`). The table:
  `superseded` gets `history [superseded]` (its node stays); `closed`,
  `resolved`, `done`, `complete` and `cancelled` (pre-lifecycle resolved), and
  `deferred` and `candidate` (drawer), get `current_node ''`, outside the
  lifecycle. A non-terminal status with an empty history (any status that is
  not `draft` nor one of those above, nor a closeout status: `active`,
  `ready_for_closeout`, `blocked`...) is backed by no transition, so it gets
  `status draft` at the entry node `ritual-execution` (an empty
  `current_node` stays empty), reported as
  `desk/tasks/<task>.md: status active -> draft` plus
  `current_node <node> -> ritual-execution` when the node moves, and its
  `summary` gets one line in front, `Migrada a draft por deskops desk update:
  estado heredado '<status>' sin history (<YYYY-MM-DD UTC>).`, followed by the
  previous summary. A non-empty history with an incoherent status is not
  migrated. Any other task the model rejects is listed under
  `Invalid task documents (not written)` with the validator's text and what its
  owner can do; it is never written. The migration writes the frontmatter
  directly because the model rejects the state, and validates the new text with
  `TaskDoc`; a task it still rejects is restored. A document sldb names with
  `store/doc-invalid` that the task listing does not cover is reported under
  `Invalid documents (not written)` with the model's rejection. `sldb stores
  check` names invalid documents and goes on, so `--apply` keeps every other
  repair (structure, lifecycle graph, models, tracking, task types, indexes); a
  store check with no JSON and a failing exit code is still an environment
  error. `--apply` exits 0
  when nothing is left and 1 while a task or another invalid document waits
  for its owner (as the dry-run does); a second run migrates nothing.

A dry run exits `1` when it finds divergence:

```bash
deskops desk update --root ../sibling
# Desk divergence report:
# - Missing store: .sldb
# - Unregistered models: ...
# Run with --apply to repair these issues.
```

### Merge two desks into one: the recipe (there is no merge command)

Átomo: `atom-desk-repair-is-owned-by-deskops`

There is deliberately no verb to merge two desks: merging two desks is a
recipe over the verbs that already exist, and it is reversible because the
absorbed desk's git history is kept. Pick the surviving desk (DEST) and the
desk being absorbed (SRC), commit both with clean trees, and work in DEST.
`tests/ops/test_desk_merge_recipe.py` executes this recipe on two synthetic
desks created with `deskops init`.

Inventory first, in both desks: `deskops list tasks|pills|rituals|boards|atoms
--root <desk>`, `sldb docs list --store <desk>/.sldb` (each document with the
model its store tracks it under), and the `models:` and `tag_namespaces:`
sections of each `.sldb/store.yaml`. Every scaffolding document seeded by
`deskops init` exists in both desks under the *same id and path*, and that is
where the collisions are:

| Collision | What happens | What to do |
| --- | --- | --- |
| `desk/config.json` (`project_identity`, queue jobs, paths) | One identity per repo, but two desks claim two | DEST's `config.json` wins and is never copied over. Keep DEST's identity, or choose the merged one with `deskops repo whoami --set <identity> --root DEST` (the only verb that rewrites `project_identity`). Do not copy SRC's `desk/registry/` wholesale: register the merged repo once (`deskops repo register`). |
| Board: `desk/tasks/Board.md`, id `board-001` | Same path and id in both desks; copying SRC's over DEST's would drop DEST's board from the working tree (it would survive only in git history) | Never copy SRC's `Board.md`. The board is a calculated view over the tracked `TaskDoc`s under `desk/tasks/`, so SRC tasks join DEST's board as soon as they are tracked (step 5) and no board is lost. Board-only declarations of SRC (its `phases`, `pills` and `rituals` lists) and its board notes are ported by hand onto the surviving board with `deskops edit board board-001 <field> <value>`; the `tasks` list itself is calculated, not copied. |
| Rituals: `desk/rituals/ritual-*.md` (`id: ritual-execution`, ...) | Same ritual ids in both; task `current_node` fields name these ids, so renaming them would orphan every task | Keep DEST's rituals. A SRC ritual with a *new* id is copied and tracked like any other document (step 5). A same-id ritual whose `steps`/`next_actions`/`advance_when` DEST customized differently is reconciled field by field with `deskops edit ritual <id> <field> <value>` after step 5 — side by side, before anything is copied. |
| Lifecycle seeds and rules: `desk/lifecycle/<edge\|type\|rule>-*.md` | Same paths in both desks, seeded from the deskops package | Do not copy SRC's seeds at all: `deskops desk update --apply` restores DEST's managed seeds (edges, types, package rules) to the installed package. A SRC-only rule file (a desk-local `RuleDoc` the package does not seed) is copied and tracked in step 5. Limit: a same-path rule SRC customized has no `deskops edit` subject; port the differing text consciously or accept the package seed — copying the file over silently does nothing, because the next `desk update --apply` rewrites it. |
| Pills: `desk/contexts/pills.md` (`id: contexts-pills`), `desk/contexts/pill-*.md` | The seeded `pills.md` collides by path and id; extra pills usually have unique ids | Keep DEST's `pills.md`; port SRC-only adjustments with `deskops edit pill contexts-pills <field> <value>`. Unique pills are copied in step 4 and tracked by `desk update --apply`. Limit: pill *body* prose has no edit verb, so a same-id pill whose body differs is merged by typing the surviving text through the modeled fields, or kept as-is with the SRC text left in SRC's git history. |
| Atoms: `desk/atoms/atom-*.md` | Unique ids copy cleanly; the same id with different content in both desks cannot coexist | Copy the unique ones (step 4). Same id, same content: drop the SRC copy. Same id, different content: keep DEST's atom, port what is missing through `deskops edit atom <id> ...`, and let `deskops atoms merge` absorb a *different* SRC atom into an existing DEST one when the SRC atom can live in DEST under its own id. References `atom:<id>` in copied tasks keep resolving to the surviving atom. |
| Task ids: `desk/tasks/task-*.md` | A copied task whose id already exists in DEST duplicates the id; ids are immutable (`deskops edit task <id> id ...` refuses, and `sldb move` changes the path, not the frontmatter id) | Copy tasks with unique ids (the normal case). For a colliding id there is no rename verb: recreate the task in DEST with `deskops add task` (a tweaked title yields a new id), port its fields with `deskops edit task`, and rewrite `depends_on`/`inherits_from` references to it. Never track a copied file under a different `--name`: the store then lists two documents with the same frontmatter id. |
| Tag namespaces: `tag_namespaces:` in `.sldb/store.yaml` | SRC may declare namespaces DEST does not (a legacy `desk/atoms/tag-namespaces.yaml` also lands here); atoms tagged with an undeclared namespace do not validate cleanly once copied | Before copying tagged documents, declare each SRC-only namespace in DEST with the meaning SRC gives it: `deskops atoms add-namespace <ns> --meaning ... --use-when ... --do-not-use-when ...`. Same namespace name with a different meaning in both desks is reconciled by hand first — there is no namespace merge. |
| Models registered in `store.yaml`: `models:` | Both desks register the same deskops model set (normal case: no collision). SRC-only models live in SRC's registry, and desk-local task types in `desk/models/*.py` | DEST's `store.yaml` wins for same-name, same-ref models. Copy SRC-only `desk/models/*.py` files and register them with `deskops desk update --apply` (it registers desk-local task types); other SRC-only model refs are registered with `sldb models add`. Limit: the same model name backed by different code in each desk is reconciled by hand — never overwrite DEST's model file silently. |

The steps, in order:

1. **Identity.** Decide DEST's `project_identity` (keep it, or
   `deskops repo whoami --set <identity> --root DEST`).
2. **Namespaces.** Declare SRC-only tag namespaces in DEST (table above),
   before any tagged document is copied.
3. **Models.** Copy SRC-only `desk/models/*.py` if any, so step 5 registers
   them; do not copy SRC's `.sldb/store.yaml` or `desk/config.json`.
4. **Copy the non-colliding documents** from SRC to the same paths in DEST:
   tasks with unique ids, unique pills, unique atoms, SRC-only rituals and
   rules, roles, steps and the like. Never copy over DEST's `Board.md`,
   `desk/contexts/pills.md`, `desk/rituals/`, `desk/lifecycle/` seeds,
   `desk/config.json` or `.sldb/store.yaml/store` state.
5. **Track what was copied.** `deskops desk update --apply --root DEST`
   tracks the documents the store's declared includes cover (the copied
   pills and atoms, and it registers copied desk-local models) and every
   TaskDoc under `desk/tasks/` the store does not track yet — copied tasks
   included — under the model the file's own `task_type` frontmatter
   selects among the desk's registered task types (an unregistered
   `task_type` tracks as the generic `TaskDoc`). A dry run reports each
   such task as untracked, so `desk update` no longer says "up to date"
   while a copied task is still untracked:

   ```bash
   deskops desk update --root DEST --apply
   ```

   Any other copied document that is still untracked afterwards gets
   tracked with `sldb docs track` under its SRC model.
6. **Port the declared collisions** the copy could not carry: SRC board
   phases/lists, same-id ritual or pill fields, same-id atom content (table).
7. **Remove leftovers with their verb.** A document copied in
   step 4 that in the end does not enter the merged desk (a duplicate pill,
   a superseded atom) is removed with the verb that owns it (`atoms delete`,
   `drawer remove`), not by `rm`.
8. **Verify against the pre-merge baseline.**

   ```bash
   deskops doctor --root DEST
   deskops view board --root DEST
   sldb stores check --store DEST/.sldb --pythonpath .
   ```

   `doctor` must report no errors that DEST did not already report before
   the merge (an "untracked" alert means step 5 missed a document), and
   `view board` must list the tasks of both desks. Only then archive SRC:
   its repository history is the provenance of everything that was
   deliberately not carried over.

Limits of the recipe, stated plainly: there is no automated textual merge
of same-id documents, no task/atom/pill id renamer, and no capture of a
same-id model's divergent code. Each of those is a conscious, by-hand
decision in steps 6-7; anything the recipe cannot carry stays reachable in
SRC's git history rather than being silently overwritten.

### Desk-only changes

Átomo: `atom-la-guia-versionada-de-deskops-dice-que-los-cambios-solo-de-desk-van-en-el-checkout-principal`

Desk-only changes go straight on the main checkout, never in a worktree. Creating a task, sending inbox notes, editing a field or committing a closeout is done with deskops in the repo main checkout on its integration branch: sync with the remote first, git add only the desk/ and .sldb files deskops touched (never git add -A: other sessions may have uncommitted work there), commit with [skip ci] and push. Worktrees are for code changes that go through a PR.

## Artifact commands

Átomo: `atom-la-forma-de-cada-artefacto-la-declara-su-modelo-y-el-registro-genera-add-edit-list-show`

The `add`, `edit`, `list`, and `show` families are generated from the artifact
registry. The same grammar applies to every artifact subject.

### Add artifacts

Átomo: `atom-la-forma-de-cada-artefacto-la-declara-su-modelo-y-el-registro-genera-add-edit-list-show`

```bash runnable
deskops add atom --root . \
  --title "Operator manual evidence" \
  --five-wh-one-plus what \
  --answer "The operator manual examples run against the real CLI." \
  --tags system:manual --tags topic:docs

mkdir -p desk/drawer/plans
echo "# Manual plan" > desk/drawer/plans/manual-plan.md

deskops add pill --root . \
  --title "Pattern: Manual examples stay runnable" \
  --summary "Executable documentation." \
  --what "What." --why "Why." --when "When." --where "Where." \
  --how "How." --how-not "How not." \
  --tags topic:docs \
  --work desk/drawer/plans/manual-plan.md --exit atom
```

A pill names the work it belongs to (`--work`: a task id, or the path of a file under
`desk/drawer/plans/`) and how it ends (`--exit`: `code`, `atom` or `delete`).

Required and commonly used flags per subject:

| Subject | Required flags | Common extras |
|---|---|---|
| `task` | `--title` | `--why`, `--goal`, `--scope`, `--task-type` (default `task.code`), `--implementation-path`, `--done-when`, `--validation`, `--from-drawer`, `--depends-on`, `--evidence` (adds kinds only), `--inherits-from`, `--atom`, `--inherit-acceptance-context` |
| `pill` | `--title`, `--what`, `--why`, `--when`, `--where`, `--how`, `--how-not`, `--work` | `--summary`, `--tags`, `--exit` |
| `atom` | `--five-wh-one-plus`, `--answer` | `--title`, `--tags`, `--provenance` |

`--validation`, `--depends-on`, `--atom`, and similar list flags accept repeated
or space-separated values. Put them last in a command when mixing with another
multi-value flag, because argparse consumes following tokens until the next
flag.

`--from-yaml <file>` loads the payload from YAML for every `add` subject.

`--evidence <kind>...` adds closeout evidence kinds to the type's (`tests`,
`commit`, `atom`, `materialization`, `document`, `external`); it cannot remove
one the type requires. Without `--task-type` the type is `task.code`. See Closeout.

### List artifacts

Átomo: `atom-la-forma-de-cada-artefacto-la-declara-su-modelo-y-el-registro-genera-add-edit-list-show`

Plural subjects list all documents of a type. `--format json` is available on
every list command.

`list tasks` and `next` (without a task selector) filter tasks by tag with
`--tag NAMESPACE:VALUE`, repeatable in AND (`--tag host:local --tag layer:cli`
combines both); `NAMESPACE:none` selects tasks carrying no tag of that
namespace. The namespace must be declared in the store's `tag_namespaces`
(`--host <value>` stays as an alias of `--tag host:<value>`). The `owner`
namespace names the person responsible for a task (`owner:jp`); `list tasks`
shows it next to `host` when present, in text and JSON output.

```bash runnable
deskops list atoms --root .
deskops list tasks --root .
```

### Show artifacts

Átomo: `atom-deskops-resuelve-documentos-por-los-selectores-de-sldb`

Singular subjects show one document by exact id, filename, stem, or a unique
slug fragment. `--format json` is available.

```bash
deskops show task <task-id> --root .
```

### Edit artifacts

Átomo: `atom-toda-escritura-de-deskops-pasa-por-la-transacción-de-sldb`

The edit grammar is:

```text
deskops edit <subject> <selector> <field> <value> [--root .]
```

Field names accept hyphens in place of underscores. Values are parsed like SLDB
field values, so JSON lists and quoted strings work. The document is re-rendered
through its model.

A section field of text whose template carries an italic placeholder paragraph
(`_Outline the expected implementation route or affected surface._` in a task,
`_Describe the incoming message with enough evidence to triage._` in an inbox
note) gets it from the template on every render, so `edit` drops from the value
any paragraph that is exactly that field's placeholder. Passing the raw section
text back with a new paragraph leaves one placeholder, the same value twice leaves
the same file, and a value that is only the placeholder empties the field. The
phrase inside a longer paragraph, a quote, a list or a code block is content and
stays. The placeholders are read from the model's template, never from a list.

```bash runnable
deskops edit atom atom-operator-manual-evidence title "Operator manual evidence (edited)" --root .
deskops edit pill pill-pattern-manual-examples-stay-runnable summary "Edited summary." --root .
```

`list` uses plural names (`tasks`, `atoms`) and `show` the singular `task`.

## Inbox, messages, and drawer

Átomo: `atom-deskops-message-es-el-unico-comando-de-mensajeria-del-desk`

### Send, list, read, and acknowledge messages

Átomo: `atom-message-is-the-cross-desk-transport-verb`

`deskops message` is the canonical cross-desk surface. Files are written to the
target desk's `desk/inbox/` as timestamped Markdown notes. Acknowledging deletes
the note (file and tracking) in the same commit; `--reason` and the path go to
`desk/retirements.jsonl`.

```bash runnable
deskops message send "Please clarify the manual example." \
  --kind unclear --title "Manual message" --root .
deskops message list --root .
deskops message read manual-message --root .
deskops message ack manual-message --root .
```

`--to <repo>` targets another registered repository. `--from <project>` overrides
the resolved sender identity.
`--desk-root` targets an explicit desk directory. `--format json|yaml` prints
the result for machines.

### Promote an inbox note to a drawer candidate

Átomo: `atom-una-nota-del-inbox-no-va-al-drawer-la-skill-el-ritual-drawer-triage-la-ayuda-de-promote-y-los-docs-l`

Inbox notes are intake. Promotion turns one note into a loose deferred candidate
under `desk/drawer/tasks/`, removes the inbox file, and records the new
candidate on the drawer board. The candidate is not yet an active task.

An inbox note that is work becomes a task with `deskops add task`, with references to
the note (in the `--from-yaml` YAML or later with `deskops edit task <id> references`),
and then `deskops message ack <note>`; if it is not work, just ack and the reason stays
in the report. `promote inbox-to-drawer-task` deletes the source note and is not the path
for notes that are work.

```bash runnable
deskops message send "Candidate work from the manual." \
  --kind suggestion --title "Manual inbox note" --root .
deskops promote inbox-to-drawer-task manual-inbox-note --root .
```

`--title <text>` overrides the candidate title.

### Remove a drawer entry

Átomo: `atom-drawer-remove-retira-un-plan-entero-los-assets-de-un-issue-y-entradas-no-md-por-stem-y-registra-reas`

`deskops drawer remove` removes the file, its tracking, and its drawer-board
bullets. It refuses when an active task records the entry in `from_drawer`
unless `--force` is passed. Any other reference to the entry is left as it is.
Each file that holds one is reported on stderr as
`alert: <entry> still referenced by <file>`, and the exit code does not change.
These references are what `sldb.api.referrers` finds over the desk graph: a
drawer-board bullet in another form, such as `` `tasks/<id>.md` ``, or a task
that names the entry. `deskops closeout` reports the files that still name the
closed task in the same way.

```bash runnable
deskops message send "Remove this candidate." \
  --kind suggestion --title "Removable candidate" --root .
deskops promote inbox-to-drawer-task removable-candidate --root .
deskops drawer remove task-removable-candidate --root .
```

## Tasks

Átomo: `atom-available-tasks-are-board-routed-work`

### Author a task from a drawer candidate

Átomo: `atom-drawers-feed-tasks-through-promotion`

There is no direct drawer-to-active promotion. A person or agent authors the
active task explicitly with `--from-drawer`. The task records `<path>@<sha>`
(the last commit of the item, which must be committed) and a `desk/drawer/tasks/`
item is deleted; a plan under `desk/drawer/plans/` is kept. `deskops origin
<task>` reads the deleted item back from git. Like every task, its type declares its
closeout evidence: `--task-type task.decision` declares `commit` and `document`.

When the `files` of a task name another repository of the desk's registry
(`deskops repo register`), `add task` prints one more line after creating it, and
creates it all the same (it never blocks and does not change the type):

```text
Files of <task-id> belong to repository <repo-id>; if the work lives there consider task_type task.external or a mirror task in its desk.
```

A file belongs to another repository when it is `<repo-id>:<path>` with a registered
id, an absolute path under that repository's registered root, or a relative path that
starts at the parent folder (`../<repo>/...`) and resolves under it. Anything else is
local. Only `files` count, not `references`; the line is not printed for `task.external`
or when every file is local. `deskops doctor` lists the same line as an alert for each
open task (not closed, resolved, done, complete, superseded or cancelled) that is not
`task.external` and has such files; it does not change doctor's exit code.

```bash runnable
git add desk/drawer/tasks/task-manual-inbox-note.md
git commit -q -m "desk: manual drawer candidate" -- desk/drawer/tasks/task-manual-inbox-note.md
deskops add task --root . \
  --title "Close a manual task" \
  --task-type task.decision \
  --why "Why." \
  --goal "Goal." \
  --scope "Scope." \
  --implementation-path "Path." \
  --done-when "Done." \
  --from-drawer task-manual-inbox-note \
  --validation "pytest tests/test_manual_smoke.py"
```

### Bind reusable context pills

Átomo: `atom-pills-are-reusable-across-tasks`

Pills are reusable atomic context, not one-to-one task artifacts. Bind the ones
whose `when`, `where`, and `how_not` match the task.

```bash runnable
deskops bind pill task-close-a-manual-task \
  pill-pattern-manual-examples-stay-runnable --root .
```

### Inspect, edit, and advance a task

Átomo: `atom-las-transiciones-del-ciclo-de-vida-de-una-tarea-son-aristas-con-efectos-declarados`

`next <task>` explains the next valid workflow action without mutating the
task; `next <task> --why` adds why this task and these actions were selected. `show task` prints the lifecycle gates and whether each holds.

```bash runnable
deskops list tasks --root .
deskops show task task-close-a-manual-task --root .
deskops next task-close-a-manual-task --root .
deskops edit task task-close-a-manual-task scope "Edited scope." --root .
deskops review record task-close-a-manual-task --kind owner \
  --evidence desk/tasks/task-close-a-manual-task.md --reason "Contract read; nothing ambiguous" --root .
deskops review dispose review-task-close-a-manual-task-owner-1 --verdict accepted --reason "Contract reviewed by the operator" --root .
deskops advance task task-close-a-manual-task --root .
deskops advance task task-close-a-manual-task --root .
```

A task leaves `ritual-execution` only with the review receipts its type asks for
(here `task.decision`: an accepted `owner` receipt on the task's current contract, so it
is recorded after the last edit). An `owner` receipt is not produced by a model:
the operator records it by hand (`engine: human`; see
[Cold context reviews](#cold-context-reviews)). The two advances move the task from `draft` to `active` and then
`ready_for_closeout`. `advance` stops at `ritual-closeout`; it never closes a
task. When no outgoing transition condition holds, it exits non-zero and names
the blocked gate.

Before applying an edge, `advance` checks it against the lifecycle the installed
deskops ships: same `relation_type`, same target ritual and same
`attributes.sets.status`. An edge that differs (a desk seeded before CC31 has
`attributes: {}`) would write a state the task model rejects, so `advance` stops
first, exits 1 and leaves the task unchanged:

```text
Error: Cannot advance task-x via task_hands_to_testing: the edge desk/lifecycle/execution-task_hands_to_testing.md does not set status active (attributes.sets.status is missing). The desk's lifecycle seeds are out of date: run 'deskops desk update --apply'.
```

`deskops doctor` reports the same seed; `deskops desk update --apply` restores it.

#### Only an edge moves a task

Átomo: `atom-las-transiciones-del-ciclo-de-vida-de-una-tarea-son-aristas-con-efectos-declarados`

`TaskDoc` declares sldb's state machine (`__state_machine__`: state `current_node`,
states `RitualDoc`, history `history`, initial `ritual-execution`, final
`complete`). `deskops advance` takes the edge with sldb's `take_transition`, which
runs the task's `on_transition` rules, applies the edge's `sets`, moves
`current_node`, appends to `history` and writes the task in one save; the edge's
post-hooks run after it, and a failing one puts the task file back as it was.
Any other write that moves `current_node` or `history` (`sldb fields update`,
`sldb docs update`, a save of `sldb serve`) is refused by sldb, and CI runs
`sldb edges states-check --since <base>` so a hand edit of the file that skipped
the graph fails the pushed range.

#### Going back from testing: `--back --reason`

Átomo: `atom-las-transiciones-del-ciclo-de-vida-de-una-tarea-son-aristas-con-efectos-declarados`

`ritual-testing` has a second outgoing edge, `task_returns_to_execution`, that
returns the task to `ritual-execution` with status `active`. It is declared with
`attributes.manual: true`: the plain `deskops advance task <id>` never takes a
manual edge, it only follows the edges without it, so its behavior does not
change. `--back` takes only the manual edges leaving the task's current node:

```bash
deskops advance task <id> --back --reason "bloqueado: falta una decision de diseno" --root .
```

The reason goes into `history` as a single string,
`task_returns_to_execution: <reason>`, and the edge's post-hooks run like those of
any other advance. `--back` without `--reason` (or with an empty one) and
`--reason` without `--back` exit with code 2. `--back` at a node with no manual
edge exits 1, blocked, with `no hay transicion de vuelta desde <node>`. An
executor that ends blocked or without changes does not advance the task at all;
the coordinator uses `--back` when a task is already in testing and must return.
Desks seeded earlier receive the edge with `deskops desk update --apply`.

#### Post-hooks on a transition

Átomo: `atom-las-transiciones-del-ciclo-de-vida-de-una-tarea-son-aristas-con-efectos-declarados`

A lifecycle `RelationDoc` may carry `attributes.hooks`, an ordered list of commands that
`deskops advance task` runs **after** it persisted the transition it took. The package
seeds declare none; the list belongs to the desk (`deskops desk update --apply` copies it whole,
in order, when it rewrites a seed, and `doctor` does not report it as drift):

```yaml
attributes:
  sets: {status: ready_for_closeout}
  terminal: false
  hooks:
  - name: notify-coordinator
    run: [scripts/notify.sh, coordinator]          # an argument list, no shell
    timeout: 60                                    # optional, integer seconds above zero (default 300)
```

A hook can also only queue work for the coordinator. `encola-especialista-de-store` on the
`testing-task_hands_to_closeout` transition appends one line, `<UTC ISO date> <task id>`, to
`runs/hooks/store-specialist.queue`:

```yaml
hooks:
- name: encola-especialista-de-store
  run: [sh, -c, 'mkdir -p runs/hooks && printf "%s %s\n" "$(date -u +%FT%TZ)" "$DESKOPS_TASK_ID" >> runs/hooks/store-specialist.queue']
  timeout: 30
```

The hook only enqueues. The coordinator dispatches the specialist with `scion start`,
following the coordinator's `scion start` recipe (in the coordinator's agents.md); the specialist leaves the store clean
and notes what it cannot fix mechanically.

Each hook runs from the desk root with `DESKOPS_ROOT`, `DESKOPS_TASK_ID`,
`DESKOPS_TRANSITION` (the relation type), `DESKOPS_FROM_NODE` and `DESKOPS_TO_NODE` in its
environment. One log per advance, `runs/hooks/<task id>/<relation type>-<YYYYMMDDTHHMMSSZ>.log`,
records each hook that ran: name, arguments, result, standard output and error. `deskops next`
and `deskops show task` list the hooks of each transition leaving the current node.

If a hook exits non-zero or exceeds its timeout, the next hooks do not run, the task goes back to
the status, `current_node` and `history` it had before the transition, and `advance` exits non-zero
with an error finding naming the hook, its exit code (or `timeout tras <n> s`) and the log path.
Only the task is restored: whatever a hook wrote elsewhere stays, so **a hook must be safe to repeat**.
A malformed entry (no `name`, no `run`, a `run` that is not a list of texts, a `timeout` that is not an
integer above zero) makes `advance` fail before persisting, naming the `RelationDoc`. Closing a task
(`closeout commit`) runs no hooks. The executor of a task runs `deskops advance task` on its task
with its evidence written, so these hooks are how a coordinator outside Scion learns it finished.

There is no manual override: a transition fires only when its condition
holds, and a blocked task stays where it is while `advance` names the gate.
Closing is `deskops closeout commit` for work that was done, `closeout
resolved-by` for work that already entered the history (for example through a
PR) before the closeout, `closeout supersede` when the task's subject no longer
exists, and `closeout retire` for a task resolved before the ritual lifecycle.
The one close a human can authorize by name is `closeout resolved-by
--authorized-by <name>`, for integrated work that never went through its review
cycle (see "Close a task whose work already entered the history"); it writes no
review receipt and the activation and closeout rules stay as they are.

### Launching the executor and tester (scion or paseo)

Átomo: `atom-cada-ejecutor-de-dispatch-trabaja-en-su-propio-git-worktree-y-reap-integra-su-rama`

`deskops dispatch` chains the deterministic steps a coordinator agent did by
hand. It reads the `dispatch` field of `desk/config.json` (without it both
subcommands exit 2 with `falta el campo dispatch en desk/config.json`):

```json
{
  "dispatch": {
    "project": "my-scion-project",
    "workspace": "/abs/path/workspace",
    "templates_dir": "/abs/path/workspace/.scion/templates",
    "context_file": "/abs/path/scion-context.json",
    "roles": {
      "executor": {"role": "deskops-executor", "harness": "pi", "model_alias": "medium", "env_config": "/abs/path/env.yaml"},
      "tester": {"role": "deskops-tester", "harness": "claude", "model_alias": "medium", "harness_auth": "oauth-token"}
    }
  }
}
```

```bash
deskops dispatch start executor --task <task-id> --root .   # or: tester
deskops dispatch status <run> --root .
```

**Runtime paseo.** With `"runtime": "paseo"` the agents run as processes of the
local [paseo](https://paseo.sh) daemon (`npm install -g @getpaseo/cli`,
`paseo start`) instead of scion containers. The scion fields (`project`,
`workspace`, `templates_dir`, `context_file`, and per role `harness`,
`model_alias`, `harness_auth`, `env_config`) are not used; each role names a
`provider` (`pi`, `claude`, `codex`, `opencode`...) and optionally a `model` and
a `mode` (e.g. `bypass` for claude):

```json
{
  "dispatch": {
    "runtime": "paseo",
    "roles": {
      "executor": {"role": "deskops-executor", "provider": "claude", "mode": "bypass"},
      "tester": {"role": "deskops-tester", "provider": "pi"}
    }
  }
}
```

- `start` writes the RunDoc and `prompt.md`, which opens with the role (the
  RoleDoc body, the run_dir and its evidence, how to end: there is no template),
  and runs `paseo run --no-wait --json --title <name> --provider ... --cwd
  <worktree or root> --label deskops.*=... "<prompt>"`. The executor runs in its
  worktree, the tester in the main checkout. A failing `paseo run` gives the
  attempt back, as a failing `scion start` does.
- `reap` reads `paseo ls --global --all --json` and treats `idle` (the turn
  ended) and `closed` (process released) as finished; it deletes them with
  `paseo delete <id>` and removes `/tmp/pytest-<name>`. Branch integration is the
  same as with scion.
- There is no container: the agent runs as the operator's user on the host, with
  its files and credentials. The executor's isolation is its git worktree.
- Paseo releases an idle agent's process after an hour (`agents.idleRuntimeCleanup`
  in `~/.paseo/config.json`); `paseo send <id> "..."` resumes the conversation.

- `start` has no agent cap: the only limit is the machine. It refuses (exit 3,
  retried by the queue through `retry_exit_codes: [3]`) when memory fails the
  queue gate (`queue_min_available_gb`, `queue_max_psi_avg60`; prints
  `ocupado: memoria ...`) or when the same task and role already has a running
  agent (prints `ocupado: la tarea ya tiene agente <name>`). Agents of other
  tasks do not block it. Otherwise it writes the template and RunDoc, runs
  `scion templates sync`, writes `<run_dir>/prompt.md` (`deskops show task` plus
  the TaskDoc) and runs `scion start`; it prints `agente <name> run_dir <run_dir>`
  and exits with scion's code. The run_dir is `runs/subagents/exec-<name>` (the
  tester adds `-testing`); if it exists the attempt-2 identity is used, and if
  that exists too it exits 5 (`sin intentos: <task> <role>`). If an existing
  attempt's run_dir already holds `result-summary.md`, the delivery is done: it
  launches no further attempt, enqueues `dispatch-reap` (when declared and not
  already queued) and exits 7 (`entrega hecha: ...`), which no seeded job
  retries (`retry_exit_codes: [3]`).
- **Worktree per executor.** `start executor` creates the branch
  `deskops/<name>` (from the local `integrate.branch`, `main` without an
  `integrate` block) and the worktree `<root>/.worktrees/<name>`, and adds
  `.worktrees/` to `.git/info/exclude` (local). If the main checkout is not on
  that branch it exits 8 and launches nothing. `prompt.md` tells the executor to
  work and commit in that path (the workspace is mounted at the same path in the
  container); desk operations keep using the main checkout. Testers get no
  worktree. If `scion start` fails the worktree and branch are removed. `reap`,
  for each finished executor, fast-forwards (or cherry-picks, when main moved)
  the commits of `deskops/<name>` onto the local branch, then removes worktree and
  branch. A conflict runs `cherry-pick --abort`, keeps worktree and branch, prints
  `<name> conflicto al traer ...` and exits 8. Two executors of different tasks
  never share working tree or index. A cherry-pick changes the commit sha; a
  fast-forward keeps it.
- **`quick_gates` (optional).** `dispatch.quick_gates` is an argv list, e.g.
  `["bash", "tools/check.sh", "--fast"]`. When declared, `prompt.md` of the
  executor requires running it (python of the container venv) with rc 0 before
  the commit, and the tester's requires it before the verdict (rc != 0 is
  FALLA). Without the field the prompts are unchanged.
- **Python in the container.** The workspace `.venv` links to the host's
  `/usr/bin/python3.12`, which the scion images (python 3.13 via uv) lack, so it
  does not start there. The generated `agents.md` of the executor and tester
  therefore opens with a "Python environment" step: `uv venv /tmp/ws-venv
  --python 3.12`, `uv pip install -e "<desk_root>[dev]" -e <sldb checkout>`, and
  `/tmp/ws-venv/bin/python` first on `PATH` (with `PYTHONPATH` unset). Measured
  at about 30 s (venv 28 s incl. 3.12 download, install 2 s). Scion has no
  start hook, so the step is an instruction, not automatic. Route (b), an image
  with python3.12, was not needed.
- `reap` stops and deletes the task's finished agents (`phase:<v>` not running,
  `activity:<v>` completed, blocked or limits_exceeded, or a `result-summary.md`
  in its run_dir) and prints `<name> <role> <reason|vivo>`; it exits 4 if any
  agent is still alive. It computes the task label from the task id alone
  (it does not read the TaskDoc), so a reap queued after `closeout commit` still
  finds and deletes the agents. If a scion stop or delete fails it prints
  `<name> <role> error:<code>`, continues with the next agent and exits 6.
- The `prompt.md` of the executor ends with the delivery rules: commit only the
  files changed for the task, named one by one (never `git add -A`, `git add -u`
  over the whole tree or `git stash`), message with trailer `Task-Id: <task id>`,
  no push, then `deskops advance task`. The tester's prompt tells it to find the
  executor's commit with `git log -1 --format=%H --grep "Task-Id: <id>"`, list its
  files with `git show --name-only`, run only the touched `tests/*.py` (plus
  `tests/test_<module>.py` of touched modules) one by one with `TMPDIR=/tmp`, and
  write `result-summary.md` with `PASA` or `FALLA` on the first line; the full
  suite is run by `integrate` on the host.

Optional `dispatch.roles_root` (in the `desk/config.json` of the TASK desk, the
one passed with `--root`): repo whose `desk/roles` holds the RoleDocs (and
whose `desk/runtimes` the template reads). `expanduser()` is applied, a
relative path resolves against the task root, default is the task root. A desk
without roles (sldb, IR) sets e.g. `"roles_root": "/abs/path/deskops"`: `start`
then finds the RoleDoc and writes the template from there, with `task_repo`
= the task desk's `project_identity` (the root directory name if missing); the
run_dir, RunDoc and prompt stay under the task root. `reap` uses no roles and
works as is with the `--root` of such a desk.

## Configuration: `config.json` and `config.local.json`

`desk/config.json` is versioned and holds only what is the same on every machine
and what deskops reads: `project_identity`, `dispatch` (the roles), `heavy_validation`,
`unowned_target`, `time_budget_minutes`, `queue_min_available_gb` and `queue_max_psi_avg60`.
`desk/config.local.json` is not versioned (it is in `.gitignore`) and is merged over
`config.json`, so a key set in both takes the local value; machine paths and
credentials go there.

- `deskops config set <dotted.key> <value> --local --root .` writes the local file;
  without `--local` it writes `config.json`. The value is read as JSON when it
  parses, else as text. `deskops config unset <dotted.key> [--local]` removes a key,
  and `deskops config localize <dotted.key>` moves one from `config.json` to
  `config.local.json`.
- `time_budget_minutes` (a number of minutes): `deskops closeout verify` adds an alert for each
  finished run of the task (its `RunDoc`, from `started_at` to `ended_at`) that took longer, and
  says how much was validation when the run's `result.json` carries `validation_seconds`. It never
  blocks the close.
- `deskops doctor` alerts on every top-level key of `config.json` that deskops does
  not read, and on every absolute path or URL with credentials in it.

## Closeout

Átomo: `atom-closeout-evidence-is-declared-at-task-creation-and-verified-exactly`

A task's type declares the evidence that closes it (`task.code`: tests + commit + atom|materialization; `task.docs` and `task.decision`: commit + document; `task.external`: external; `task.aggregate`: commit only (no children clause); `task.refactor`: task.code's evidence plus goldens). `--evidence` only adds kinds to the type's, never removes one. `deskops closeout verify`
checks exactly that set for a board-routed task, nothing more and nothing less,
and prints `esta tarea declaró X; encontré Y` (declared X; found Y):

| Evidence | What counts |
|---|---|
| `tests` | an existing `.py` file under `tests/`, optionally with `::node`, or a `pytest <path>` reference |
| `atom` / `materialization` | one gate: every path in `files` needs a link: an atom the task declares (`atoms` or an atom in `references`) whose provenance or text cites the path or a directory containing it (any file type: `.tsx`, `.css`, a build directory), a graph edge from the file to an atom, a materialization targeting it, or a routed follow-up reference (`task:<id>`, `issue:<id>`, a `desk/tasks` or `desk/drawer` `.md`); exempt in a desk without local atom documents |
| `commit` | a lowercase 7-40 character commit id resolving to `HEAD` or an ancestor |
| `document` | an existing `.md`, `.rst`, `.txt`, `.adoc`, or `.yaml` file in `references` or `files`, outside `tests/` and `desk/tasks/` |
| `external` | an `http(s)` URL in `references`, for work tracked outside the repository |

Changed `.py` files in a task that did not declare `tests` print a visible alert
without blocking. A task created before the field existed is gated as code and
alerted to declare its evidence with
`deskops edit task <id> closeout_evidence '["commit", "document"]'`.

Verify before adding evidence. It exits `1` and prints the missing gates:

```bash
deskops closeout verify --root . --task task-close-a-manual-task
```

The manual task was authored with `--task-type task.decision`, so its type declares
`commit` and `document`: the gate asks for no test file. The example still writes
`tests/test_manual_smoke.py` because the task's `--validation` names it, and
the `pytest ...` reference is extra context the gate does not read. The atom
file is the document evidence. The commit reference must already exist, so use
an earlier commit such as the repository seed or the authoring commit. The
closing commit does not exist yet.

```bash runnable
mkdir -p tests
cat > tests/test_manual_smoke.py <<'EOF'
def test_manual_smoke():
    assert True
EOF

commit="$(git rev-parse HEAD)"
deskops edit task task-close-a-manual-task references \
  "[\"desk/atoms/atom-operator-manual-evidence.md\", \"pytest tests/test_manual_smoke.py::test_manual_smoke\", \"$commit\"]" \
  --root .
deskops edit task task-close-a-manual-task files \
  '["desk/atoms/atom-operator-manual-evidence.md"]' --root .
deskops closeout verify --root . --task task-close-a-manual-task
```

`deskops closeout commit` creates the closing commit itself. It offers two
routes:

- `--run-dir runs/subagents/<dir>` links the commit to subagent run evidence
  and adds `Task-Id`, `Run-Dir`, `Run-Id`, and `Session-Sha256` trailers.
- `--no-run --reason "<why>"` closes manually and adds `Task-Id`,
  `Closeout-Mode: manual`, and `Closeout-Reason` trailers.

Either route removes the task bundle from `desk/tasks/`, removes it from
`desk/tasks/Board.md`, records the commit in `runs/subagents/index.jsonl`, and
commits only the paths it staged. Unrelated staged work stays staged. `--paths`
accepts files and directories.

```bash runnable
deskops closeout commit --root . \
  --task task-close-a-manual-task \
  --no-run --reason "Operator manual runnable example" \
  --paths desk/atoms/atom-operator-manual-evidence.md tests/test_manual_smoke.py
```

A subagent-run closeout instead looks like:

```bash
deskops closeout commit --root . \
  --task task-close-a-manual-task \
  --run-dir runs/subagents/20260101-120000-task-close-a-manual-task \
  --run-id 6046eaef \
  --session ~/.pi/agent/sessions/<dir>/6046eaef/run-0/session.jsonl \
  --paths desk/atoms/atom-operator-manual-evidence.md tests/test_manual_smoke.py
```

### Supersede or retire a task

Átomo: `atom-closeout-resolved-by-cierra-una-tarea-cuyo-trabajo-ya-entró-por-pr`

Two closes skip the evidence gates because no work is being proven.
`closeout supersede` closes a task whose subject no longer exists. `closeout
retire` removes a task whose status is already `resolved`, `closed`, `done`,
`complete` or `cancelled`, as pre-lifecycle tasks are, or `superseded`,
`deferred` or `candidate` with an empty history (what a desk migrated before
CC31 left; a `superseded` task with only its `superseded` record, what
`desk update --apply` makes of it, too). Retire reads the task's frontmatter, so it also removes a task its
model rejects. `closeout supersede` also closes a task
its model rejects (a lifecycle no migration decides, such as a `draft` after
`task_hands_to_closeout`): it reads the frontmatter and writes nothing into the
task, with the same commit and trailers. Both close one invalid task while others remain invalid:
sldb names the others with `store/doc-invalid` and goes on. Both need `--reason` and at least one
`--ref` (an ancestor commit; supersede also accepts an existing path), make
exactly one closing commit with `Closeout-Mode: superseded` or
`Closeout-Mode: legacy-resolved` trailers, and take the task off the Board.

```bash runnable
deskops add task --root . \
  --title "Superseded manual task" \
  --task-type task.docs \
  --goal "Goal." --scope "Scope." --validation "pytest"
deskops closeout supersede --root . \
  --task task-superseded-manual-task \
  --reason "The feature this task targeted was removed before any work started" \
  --ref "$(git rev-parse HEAD)"
```

```bash
deskops closeout retire --root . \
  --task task-already-resolved \
  --reason "Resolved before the ritual lifecycle existed" \
  --ref 3900ad4
```

### Register a generated artifact

A report, diagnosis or proposal that Claude or the desk generates is registered in the desk, so
that one nobody reads, or that never ran, can be found and deleted (JP, 2026-11-19):

```bash
deskops add artifact docs/diagnostico.md --title "Diagnóstico VSM" --producer agent:claude \
  --consumer human:jp --source desk/tasks --regenerate "make diagnostico" --ran --root .
deskops artifact ran diagnostico-vsm --root .   # it was generated again: stamps last_run
```

`deskops doctor` alerts on each registered artifact whose file does not exist, that has no
consumers, or that never ran. The fix is to delete the artifact or to declare who reads it.

### Close a task inside its PR

In a repo where work enters through PRs, the task is closed on the PR branch, before the PR is
integrated: the commit that deletes the task travels with the code. After the code commit,
`deskops closeout commit --root . --task <id> --no-run --reason "PR #<N>" --paths desk/tasks/<id>.md`
on the same branch. The PR carries `desk/PRS/pr-<N>.md`, and CI runs:

```bash
deskops pr check --pr <N> --base origin/<integration-branch> --root .
```

With `--base`, a `task-` origin that the PR deletes from `desk/tasks` must be deleted by a closeout
commit of the PR itself (`Task-Id` and `Closeout-Mode` trailers in `<base>..HEAD`); a task deleted by
hand fails. A task the PR does not delete stays open: the PR only advances it. After the merge,
`deskops reconcile` lists any task that entered without being closed.

### Close a task whose work already entered the history

Átomo: `atom-closeout-resolved-by-cierra-una-tarea-cuyo-trabajo-ya-entró-por-pr`

`closeout resolved-by` closes a task whose work was already committed, for
example merged through a PR, before anyone ran its closeout. It does not ask for
an atom per changed file. Its evidence is a `--reason`, at least one `--ref`
that is a commit at HEAD or an ancestor (further refs may be ancestor commits or
http(s) URLs, such as the PR), and at least one `--test` that the tests gate
accepts for the task's `files` (a test file of the repository's toolchain: under
a `tests/` directory, a Clojure `*_test.clj[cs]` under `test/`, or a path
matching the desk's `closeout_test_patterns` in `desk/config.json`). A
`task.docs` or `task.decision` instead may cite a `--validation` command from
its Validation section as its evidence. A ref, test or validation that does not resolve is refused
and nothing is written. It makes exactly one closing commit with
`Closeout-Mode: resolved-by`, `Closeout-Reason`, one `Closeout-Ref` per ref and
one `Closeout-Test` per test; the commit deletes the task as it is (its state
moves only by an edge of the graph, so no closing status is written into it) and
it leaves the Board. `--paths` adds paths to the closing commit
and `--message` replaces its subject. Like supersede, it also closes a task its
model rejects (a lifecycle no migration decides, such as a `draft` after
`task_hands_to_closeout`): it reads the task's `files` and history from the
frontmatter, applies the same ref and test gates and makes the same closing
commit with the same trailers. With a
store, each of the three closes its invalid task while another one of the same
model remains invalid: sldb names it with `store/doc-invalid` and goes on, so
the tasks can be closed one after the other. Tasks that are not the one being
closed can also be migrated with `deskops desk update --apply` or decided by
hand.

```bash
deskops closeout resolved-by --root . \
  --task task-fix-thing \
  --reason "The fix entered main through PR #42 before the closeout" \
  --ref 9f64f0f --ref https://example.com/org/repo/pull/42 \
  --test tests/test_fix_thing.py
```

When the task's code entered another repository (a task.code of a coordinating
desk whose code lives in a sibling repo), qualify the ref and the test with that
repository's id: `--ref <repo-id>:<sha>` and `--test <repo-id>:<test path>`.
The id is looked up in the desk's own registry, `desk/registry/repo-*.md`,
written by `deskops repo register`. The reference is cut at its first `:`: when
what comes before it is a registered id, the rest is checked in that
repository's registered root, with the same rules as a local reference (a
lowercase commit id that is its HEAD or an ancestor; an existing test file of
that repository's toolchain under one of its test locations, optionally with a
pytest `::node`). The
task's `files` do not widen where another repository's tests live. A prefix
that is not a registered id (or a reference without `:`) is checked locally as
before, and a prefix naming the desk itself (its `project_identity`, or a
registered repository whose root is the desk's root) is local. A registered
repository whose root is missing on this machine refuses the close with
`Registered repository <id> is not at <path> on this machine.` and writes
nothing. The closing commit is the same, made in the desk's repository, and its
`Closeout-Ref` and `Closeout-Test` trailers keep each reference as written
(`Closeout-Ref: infra:87671716`). `closeout verify`, `closeout commit` and
`closeout supersede` still accept only local evidence.

```bash
deskops repo register infra --path /srv/infra --id infra
deskops closeout resolved-by --root . \
  --task task-wire-infra \
  --reason "The code entered infra through PR #7" \
  --ref infra:87671716 --ref https://example.com/org/infra/pull/7 \
  --test infra:tests/test_wire.py
```

#### Manual close with a human's permission

Átomo: `atom-closeout-resolved-by-cierra-una-tarea-cuyo-trabajo-ya-entró-por-pr`

A task whose work is already integrated (its PR merged in the repository that
owns the code) but that never went through its review cycle cannot pass the
activation rule (preflight and bundle receipts) or the closeout rule (evidence
and goldens receipts): those receipts would describe reviews that did not
happen, and recording them as accepted would be inventing them. When the human
who owns the desk explicitly allows closing it anyway (JP, 2026-11-30), add
`--authorized-by <name>` to `closeout resolved-by`, with the name of that human
and a `--reason` that says why and where the work was integrated:

```bash
deskops closeout resolved-by --root . \
  --task task-integrated-without-review \
  --reason "Integrada en PR #5; JP autoriza cerrarla sin el ciclo de revisión" \
  --ref 19327c7996e385f1727308db491528ae41270007 \
  --authorized-by JP
```

It is never the default and an agent uses it only when that human said so in
the session. With it `--test` is optional (a test that is given is still
checked); `--reason` and at least one `--ref` that is HEAD or an ancestor
commit are still required, and a blank name is refused. No review receipt is
written. The closing commit carries, besides the resolved-by trailers,
`Closeout-Authorized-By: <name>` and `Closeout-Review: none (manual close with a
human's explicit permission; no review receipt was recorded)`, and the run index
entry records `authorized_by`. Closing removes the task, so the closing commit is
where the trace lives (`git log --grep 'Closeout-Authorized-By'`). `closeout
commit`, `advance` and the activation and closeout rules are unchanged: this
permission does not skip reviews when a task is activated or executed.

## Atoms

Átomo: `atom-atom-lifecycle-is-complete-create-from-source-split-merge`

Atoms are the durable knowledge layer. The `atoms` commands cover namespaces,
provenance-preserving
creation, splitting, merging, deletion, and validation.

### Namespaces and the domain parents

Átomo: `atom-domain-crossroads-are-mandatory-parents`

A domain tag such as `domain:manual.docs` needs a written crossroad for every
parent path, created top-down. Crossroads describe what hangs below a path.
sldb checks it (and that every atom or protoatom namespace is declared) as its
tag family, from the declaration `deskops init` and `deskops desk update --apply`
write in `.sldb/store.yaml`; a desk without a store checks neither. See
`docs/atoms.md` ("Who checks the namespaces and the domain parents").

```bash runnable
deskops atoms add-namespace manual \
  --meaning "Manual-only tags" \
  --use-when "Operator manual examples" \
  --do-not-use-when "Durable knowledge" \
  --example manual:example --root .

```

### Create an atom from a source

Átomo: `atom-atom-lifecycle-is-complete-create-from-source-split-merge`

`atoms create` preserves exact provenance from a pill field, a missing graph
finding, or a diagram source.

```bash runnable
deskops atoms create atom-from-manual-pill \
  --five-wh-one-plus what \
  --from-pill pill-pattern-manual-examples-stay-runnable \
  --root .
```

Other source routes:

```bash
deskops atoms create atom-from-graph \
  --five-wh-one-plus what \
  --from-graph source-id->target-id \
  --graph .deskops/graph.json --root .

deskops atoms create atom-from-diagram \
  --five-wh-one-plus what \
  --from-diagram docs/diagrams/example/source.mmd --root .
```

### Merge, delete, and validate

Átomo: `atom-atom-lifecycle-includes-validate-and-delete-with-inbound-reference-guard`

Merge rewrites every reference to the source atom so that it names the target,
in the same transaction as the merge. It covers fields such as a task's
`atoms`, `atom:atom-<source>` anywhere in a task or issue, and a bare
`atom-<source>` under a Related Atoms heading. The source stays as a redirect
stub. `atoms delete` finds the same references.

```bash runnable
deskops add atom --root . \
  --title "Merge source manual atom" \
  --five-wh-one-plus what \
  --answer "One."
deskops add atom --root . \
  --title "Merge target manual atom" \
  --five-wh-one-plus what \
  --answer "Two."
deskops atoms merge atom-merge-source-manual-atom \
  --into atom-merge-target-manual-atom --root .

deskops add atom --root . \
  --title "Delete manual atom" \
  --five-wh-one-plus what \
  --answer "Temporary."
deskops atoms delete atom-delete-manual-atom --root .

deskops atoms validate --all --root .
deskops list atoms --root .
```

`list atoms` and `show atom` are the current spellings; `atoms list` and
`atoms show` are deprecated aliases. `atoms delete` refuses to delete an atom with inbound references
unless `--force` is passed.

### Architecture decisions: `atom.adr`

Átomo: `atom-pron-queda-archivado-y-la-puerta-al-store-es-la-api-de-sldb`

An accepted architecture decision is an atom of type `atom.adr`: it answers *why*, with the
decision as the answer, and adds `decided_on`, `decided_by`, `context`, `consequences`, an optional
`alternatives` (what was discarded) and `references` (what the decision applies to). The type is a
model, `AtomAdrDoc`, that only adds fields to `AtomDoc` (`deskops/core/models/adr.py`, registered in
`ATOM_TYPE_MODELS` like `TASK_TYPE_MODELS`); the untyped atom is unchanged. A decision still
pending is not an atom: it is a `task.decision`, which closes citing the ADR in its `atoms` field.

```bash
deskops add atom --atom-type atom.adr --root . --title "pron queda archivado" \
  --decided-on 2026-11-25 --decided-by "JP" \
  --context "..." --answer "The decision." --consequences "..." \
  --references sldb/docs/architecture/pron-is-archived.md
```

An ADR has two states, `accepted` and `superseded`. Replacing one is declared when the new ADR is
created, and `deskops` flips the earlier one:

```bash
# replaces atom-old-decision in full: it becomes superseded
deskops add atom --atom-type atom.adr --root . --title "New decision" ... --supersedes atom-old-decision
# replaces only one section: the earlier ADR stays accepted
deskops add atom --atom-type atom.adr --root . --title "New decision" ... \
  --partial-supersedes atom-old-decision --superseded-section "pron is a semantic shell"
```

Each replacement is also a `supersedes` `RelationDoc` under `desk/supersessions/` (its
`attributes.section` names the replaced section of a partial one). Two seeded `RuleDoc`s
(`on_check`, `deskops/data/rules/`) guard the type; `sldb rules check` runs them:

- `rule-adr-owner-receipt`: the ADR needs an `owner` receipt, accepted and intact, whose subject is
  the ADR. Record it with `deskops review record <atom-id> --kind owner --reason "..." --root .`
  and only the owner disposes it: `deskops review dispose <review-id> --verdict accepted ...`.
- `rule-adr-supersedes`: no `accepted` ADR is fully replaced by another `accepted` one (a partial
  replacement is ignored).

`deskops list atoms --type atom.adr` lists only the `accepted` ADRs; add `--all` to see the
superseded ones too. The plain `deskops list atoms` is unchanged.

## Cold context reviews

Átomo: `atom-review-attestations-state-only-what-was-actually-read`

`deskops review` runs the cheap isolated reviewer from
`desk/rituals/context-review.md` and writes the receipts (`ReviewDoc`) under
`desk/reviews/`. The default engine is the `runtime-pi-deepseek-flash` profile
seeded under `desk/runtimes/` by `deskops init` and `deskops desk update --apply`;
`--engine` picks any other `RuntimeProfileDoc` under `desk/runtimes/`. Every run
also writes ritual evidence under
`runs/subagents/<run>/context-review/<key>/<sha>/attempt-N/`.

The reviewer is an external model process, so these examples are illustrative
only; they are not part of the runnable walkthrough.

```bash
deskops review preflight task-fix-thing --root .
deskops review bundle task-fix-thing --root .
deskops review node desk/drawer/plans/mi-plan N01 --root .
deskops review status task-fix-thing --root .
deskops review dispose review-task-fix-thing-preflight-1 --verdict accepted --reason "..." --root .
```

An unchanged input is not reviewed again; a second run does not call the model.
`review status` compares the SHA-256 of the exact current builder input bytes
with all receipts for the key. No receipts means `missing`; receipts with no
matching input mean `stale`, regardless of their old verdict. Among matching
receipts, priority is `accepted`, `rejected`, `pending` (reported as `reviewed`),
then `incomplete`: reported as `technical_failure` when its reason is `technical`
(the run failed by transport or quota), and as `incomplete` when a person
disposed it as incomplete with another reason. A current accepted
receipt therefore survives later rejected or failed attempts. Task subjects
use the same task id whether plain or pinned with a SHA-256 anchor. Status
preserves receipts and run evidence and does not change lifecycle gates.
See [the source atom](../desk/atoms/workflow-model/atom-review-status-preserves-current-dispositions.md).

`--max-attempts` (default 2) caps the good
attempts per key; `--force --reason` is the only way to re-review a key whose
input already has a good attempt. Reaching the cap ends the command with an
error naming the cap instead of silently skipping the review: use
`--force --reason` to re-review, or raise `--max-attempts`. Below the cap, an
unchanged input is still reported as `unchanged` without calling the model.
A transport failure (non-zero exit, timeout,
or output without `REFORMULACION`) is recorded with `technical_ok: false` and a
`verdict: incomplete` / `reason: technical` receipt, kept separate from
comprehension findings.

Reproduction, goldens and owner receipts are not produced by a model: whoever
operates the desk records them with the evidence they checked, and disposes of
them like any other receipt.

```bash
deskops review record task-fix-thing --kind reproduction --evidence runs/repro.log --reason "..." --root .
deskops review record task-fix-thing --kind owner --reason "approved by the owner" --root .
```

`record` writes a `ReviewDoc` with `verdict: pending`, `engine: human`, `actor`
from the desk identity, and the evidence paths in `summary`. Each `--evidence` is
an existing file inside the root; anything else fails with
`Error: evidence not found: <path>` (exit 1) and writes nothing. `reproduction`
and `goldens` need at least one `--evidence`; `owner` may carry only `--reason`.
`input_sha256` is the SHA-256 of `<path>\n<content>\n` for each evidence file,
paths relative to the root, sorted and without repeats (empty without evidence).
`--kind` accepts `reproduction`, `goldens`, `owner`, `preflight` and `bundle`;
`node` comes from its own command. `deskops review dispose <review-id>` writes
the verdict.

A desk with no model to run the reviewer can
still record `preflight` and `bundle` receipts by hand. `--operator <name>` is
required for those two kinds; without it the command fails and writes nothing.
The receipt keeps `engine: human`,
names the operator as its `actor`, and says `no model available` in its title
and `summary`, so nobody mistakes it for a model review. It is not a stand-in
for `deskops review preflight|bundle` on a desk where the model runs, and it
does not activate a task: the `task.code`, `task.debug`, `task.docs` and
`task.external` activation rules require a `preflight` (and `task.code` also a
`bundle`) with `engine != "human"`. Only the hand-recorded kinds above
(`reproduction`, `goldens`, `owner`) activate their task types. 
```bash
deskops review record task-fix-thing --kind preflight --operator "Ana" --evidence desk/tasks/task-fix-thing.md --reason "read the contract; no ambiguity" --root .
deskops review dispose review-task-fix-thing-preflight-1 --verdict accepted --reason "..." --root .
```

## Verb coverage

Átomo: `atom-ningun-documento-nombra-un-comando-flag-o-ruta-que-no-exista-en-el-codigo`

This table maps every CLI verb to the section that documents it.

| Verb | Section |
|---|---|
| `doctor`, `status` | Check desk health |
| `bootstrap` | Help and bootstrap |
| `init` | Initialize the repository |
| `message send/list/read/ack` | Send, list, read, and acknowledge messages |
| `promote inbox-to-drawer-task` | Promote an inbox note to a drawer candidate (deletes the note; not the path for notes that are work) |
| `drawer remove` | Remove a drawer entry |
| `add task/tasks/pill/atom` | Add artifacts (`add tasks` creates several from a YAML list) |
| `edit ...` | Edit artifacts |
| `bind pill` | Bind reusable context pills |
| `next`, `next --why`, `next --diagram` | Inspect the lifecycle graph; Inspect, edit, and advance a task |
| `list tasks/atoms` | List artifacts |
| `show task` | Show a task |
| `advance task` | Inspect, edit, and advance a task |
| `repo register/whoami` | Repository identity and the ecosystem registry |
| `desk install/list/prune/update` | Desk scaffold, migration, and repair |
| `atoms citations` | Atoms |
| `atoms add-namespace/validate/create/delete/merge` | Atoms |
| `closeout verify/commit` | Closeout |
| `closeout supersede/retire/defer` | Supersede or retire a task |
| `closeout resolved-by` | Close a task whose work already entered the history |
| `config set/unset/localize` | What goes in `config.json` and what in `config.local.json` |
| `dispatch start/reap`, `runs register/list` | Launching the executor and tester (scion or paseo) |
| `view board/task/drawer/inbox/agents`, `owner` | Repository identity and the ecosystem registry |
| `review node/preflight/bundle/status/dispose/record` | Cold context reviews |
