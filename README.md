---
atoms:
- id: atom-docs-are-human-facing-atom-materializations
  role: documents
- id: atom-deskops-owns-workflow-not-document-infrastructure
  role: documents
- id: atom-sldb-is-read-write-edit-surface
  role: documents
- id: atom-spec2viz-mirrors-sldb-for-diagrams
  role: documents
- id: atom-cli-should-match-spoken-workflow-language
  role: documents
- id: atom-desk-test-root-precedence-is-explicit
  role: documents
---
# deskops

Source atoms are declared in the YAML frontmatter.

Workflow-domain instance built on top of `sldb`.

This repo owns the operational surfaces that should not live inside generic `sldb` infrastructure: `desk/`, deferred drawer work, workflow-native models, pills, rituals, atoms, and materializers.

Understanding `deskops` requires understanding `sldb` first: `sldb` owns structured Markdown infrastructure for querying, writing, and editing modeled documents, while `deskops` owns the workflow-domain instance built on top of it.

## Layout

Átomo: `atom-las-capas-de-deskops-son-nucleo-operacion-y-mantenimiento-y-uso-en-paquetes-separados`

- `desk/` - active and deferred workflow surfaces
- `docs/` - durable deskops-specific documentation
- `tests/` - workflow-domain tests

Durable guides currently include:

- `docs/quickstart.md`
- `docs/operator-manual.md`
- `docs/faq.md`
- `docs/workflow-policy-reference.md`
- `docs/atoms.md`
- `docs/how-to-report.md`
- `docs/how-to-test-ux-cli.md`
- `docs/capas.md` - one page per layer: core, ops/operations, surfaces

Project agent guidance versioned in this repo:

- `.pi/skills/deskops-task-lifecycle/SKILL.md` (the tracked Pi skill; other `.pi/skills/` copies are machine-local and gitignored, so they are not routing source)
- `.claude/skills/deskops-workflow/SKILL.md`
- `docs/agent-system-prompts/README.md`

Parallel opencode copies also exist under `.opencode/skills/`.

Claude Code uses `.claude/skills/deskops-workflow/` (`SKILL.md` plus `references/deskops-cli.md`
and `references/vocabulary.md`; diagram work routes to the IR repo `use-specir` skill). This is the versioned copy: on each machine,
`~/.claude/skills/deskops-workflow` is a symlink to it, so the skill is the same in every repo that uses deskops
and on every machine that pulls this repo:

```bash
ln -sfn "$(pwd)/.claude/skills/deskops-workflow" ~/.claude/skills/deskops-workflow
```

Edit the skill here, not in `~/.claude/skills/`, and commit it with the CLI change it documents.

## SLDB Boundary

Átomo: `atom-deskops-es-un-paquete-sobre-sldb-api-y-no-importa-internos-de-sldb`

`sldb` owns reusable structured-document infrastructure:

- `StructuredNLDoc` model contracts
- reversible Markdown templates using `⸢rev•field⸥` markers
- structured document creation and updates
- field extraction from Markdown into model payloads
- field-level query, update, append, clean, create, and remove commands
- section ownership for fields
- store tracking, integrity hashes, recovery, and composition primitives

`deskops` owns workflow-domain surfaces:

- active tasks and boards
- rituals, the task lifecycle graph (rituals as states, sldb relations as gated transitions), and gates
- transient pills and inbox notes
- durable atoms and materializers
- drawer triage for deferred work

Fields are already first-class in `sldb`. Do not create desk-local field documents just to make fields reusable, queryable, writable, or editable. Use `sldb docs`, `sldb fields`, `sldb sections`, `sldb ast`, and tracked document payloads for that.

Use `sldb` as the preferred write/edit path for modeled Markdown: `sldb docs create`, `sldb docs update`, `sldb fields update`, `sldb fields append`, `sldb fields clean`, and `sldb fields remove` should be preferred over ad hoc file edits whenever the document is tracked by a `StructuredNLDoc` model.

If that SLDB path does not work, capture the failure in the sibling `sldb` repo's inbox with the failing command, expected behavior, actual behavior, and relevant model/document references. Do not silently bypass SLDB or reimplement the missing field/document behavior inside `deskops` before the SLDB issue is recorded.

Artifact schema vocabulary (`id_pattern`, `status_default`, `tags`) lives as class attributes of the models in `deskops/core/models`; `desk/fields/` should not become a human-facing workflow surface or duplicate SLDB's field model.

Model changes should use SLDB's model workflow where possible:

- `sldb models add <model-ref> --store .sldb --pythonpath .`
- `sldb models template edit <ModelName> --input <template.md> --store .sldb --pythonpath .`
- `sldb models fields add <ModelName> <field> --type <type> --description <text> --store .sldb --pythonpath .`
- `sldb models fields remove <ModelName> <field> --store .sldb --pythonpath .`
- `sldb models validate <ModelName> --store .sldb --pythonpath .`
- `sldb models validate <ModelName> --promote --store .sldb --pythonpath .`

Use physical search for concrete names, paths, field paths, document names, and section titles:

```bash
sldb find title --in physical --store .sldb --pythonpath .
sldb find desk/atoms --in physical --store .sldb --pythonpath .
```

Use semantic search for model semantics, document tags, and meaning-oriented discovery:

```bash
sldb find topic:atoms --in semantic --store .sldb --pythonpath .
sldb find type.knowledge.atom --in semantic --store .sldb --pythonpath .
```

Use `--in both` when unsure, and `--global` when the local store should include linked/federated stores.

Maintain the semantic store with:

```bash
sldb stores check --store .sldb
sldb stores update --store .sldb --pythonpath .
sldb stores build --check --store .sldb
```

## Migrating an old `.sldb` layout

Átomo: `atom-en-deskops-el-store-de-sldb-se-versiona-entero-y-solo-la-caché-se-ignora`

Only `.sldb/store.yaml` is versioned; `.sldb/core/` (sldb's derived index) is ignored by git.
`deskops doctor` reports the old layout as an error (and never prints "Desk is healthy") while
any of these signals remains: `.sldb/runtime/` exists, `.sldb/journal` exists, or the root
`.gitignore` has a line ignoring `.sldb/core` or `.sldb/runtime`. `deskops init` refuses such a repo
with the same remedy. Per repo:

1. Catch up with the integration branch.
2. `sldb stores build --store <repo>/.sldb` (rebuilds the old store instead of migrating its layout).
3. `git status`: if `.sldb/core/` was ignored it now shows as new.
4. `git add .gitignore .sldb` (never `git add -A`).
5. `deskops doctor --root .`
6. Commit with `[skip ci]` and push.
7. Tell the other sessions of the repo.

## specIR Boundary

Átomo: `atom-el-mecanismo-de-notaciones-queda-en-sldb-y-su-contenido-pasa-a-specir`

`spec2viz` is retired; it continues as specIR (the `IR` repo, command `specir`). specIR owns diagram content: notations, spec classes, extraction from code and text exports. `sldb` owns the mechanism that resolves and validates a spec against its notation, and `graph_ui` is where a diagram is drawn and edited; rendered text or static HTML/SVG is for inline use and export.

A diagram has a structured YAML spec as its source of truth; Mermaid, PlantUML, SVG, or other rendered outputs are projections.

Common commands:

```bash
sldb notations validate <diagram-spec.yaml>
specir diagram render <diagram-spec.yaml> --renderer mermaid --out <output-dir>
specir diagram render <diagram-spec.yaml> --out <output-dir>
specir diagram schema --type <type> --out <schema.json>
```

For `docs/diagrams/`, prefer this rule:

- structured YAML specs are editable source
- `.mmd`, PlantUML, SVG, or rendered diagram files are generated projections
- if a generated diagram is wrong, fix the YAML source or the renderer, not only the generated output
- if specIR cannot express or render the needed diagram, capture the gap in the `IR` repo's inbox before creating a deskops-specific workaround

The intended parallel is:

- `sldb`: structured data plus model contract -> Markdown document and field/query/edit surface
- specIR: structured diagram spec plus notation -> diagram, drawn in `graph_ui` or exported as text

Both exist to reduce drift by making the structured source explicit and regenerating the human-facing projection from it.

## Install

Átomo: `atom-deskops-es-un-paquete-sobre-sldb-api-y-no-importa-internos-de-sldb`

Install `deskops` from this repo checkout:

```bash
pip install -e .[dev]
```

If `sldb` is not already available on the machine, `deskops` can bootstrap it from the sibling checkout at `../sldb`.

Only `.sldb/store.yaml` is versioned: it declares the store. `.sldb/core/` holds sldb's derived SQLite index and is ignored by git, like `.sldb_cache/` (only its lock). After cloning, build the index once:

```bash
sldb stores build --store .sldb
```

Recommended first-use flow:

```bash
deskops bootstrap
deskops init .
deskops add task --title "First task" --task-type task.docs --goal "..." --scope "..." --validation "..."
```

`deskops add task --task-type` names the type (default `task.code`): the task's type declares the evidence `deskops closeout` will verify (`docs/quickstart.md` walks through it).

`deskops bootstrap` will:

- install or repair `sldb` from the sibling checkout when it is missing
- initialize the global store at `~/.sldb` when needed
- register the `deskops` models into that global store

`deskops init <path>` will:

- ensure the bootstrap prerequisites are ready
- create a local `.sldb/` store under the target repo when missing
- scaffold `desk/` when missing

## Per-project desk config precedence

Átomo: `atom-docs-configuration-md-explica-que-es-configuracion-en-deskops-y-como-se-declara-un-tipo-de-tarea`

Each desk can declare tracked shared config in `desk/config.json` and optional machine-local overrides in `desk/config.local.json`.

For root/sandbox resolution, precedence is authoritative:

1. explicit CLI flag such as `--root`
2. `DESKOPS_TEST_ROOT`
3. `desk/config.local.json`
4. `desk/config.json`
5. built-in defaults

`desk/config.local.json` is intended for disposable local overrides such as sandbox settings; tracked shared expectations such as `versions.desk_format` belong in `desk/config.json`.

## CLI

Átomo: `atom-todo-sustantivo-de-primer-nivel-del-cli-de-deskops-está-clasificado-una-sola-vez-en-su-gramática`

Run the installed entrypoint as `deskops`, or use the module form from this repo checkout.

```bash
deskops --help
python -m deskops --help
```

Current commands (`deskops --help` is authoritative; `docs/operator-manual.md` documents the verbs it covers and its verb-coverage table maps each one to its section):

- `deskops about`, `deskops faq` - orientation
- `deskops doctor` (`deskops status` is a deprecated alias)
- `deskops bootstrap`, `deskops init`
- `deskops message send/list/read/ack`
- `deskops promote inbox-to-drawer-task`, `deskops drawer remove`, `deskops retire`, `deskops issue close/list`
- `deskops add/edit/list/show <artifact>` - tasks, pills, rituals, boards, atoms, materializations, repositories, roles, runtime-profiles, inbox-notes, faq-docs, steps (edit also takes `review`)
- `deskops bind pill`, `deskops next`, `deskops advance task`
- `deskops closeout commit/supersede/defer/retire/resolved-by/verify`
- `deskops repo register/whoami/remove`, `deskops owner`
- `deskops desk install/migrate/replace/update`
- `deskops atoms ...` (namespaces, crossroads, protoatoms, create/merge/delete/validate/reorganize/tree/citations)
- `deskops queue add/run/list/job set`, `deskops dispatch start/reap`, `deskops runs register/list`
- `deskops test targeted`, `deskops integrate`, `deskops mcp install`, `deskops view board/task/drawer/inbox/agents`
- `deskops config set`, `deskops tags migrate`
- `deskops graph build/neighbors/missing/reflect` (`graph build` without `--output` and `graph reflect` findings are derived payloads in the store's SQLite index via `sldb.api.save_derived`/`load_derived`, not loose files; `graph build --output <path>` still writes that export file)
- `deskops materialize`, `deskops drift check`
- `deskops runtime init/status/attach/stop/workers/supervise/template`

## Testing

Átomo: `atom-la-suite-de-deskops-en-un-solo-proceso-cabe-en-memorymax-2g-gracias-a-una-fixture-autouse-que-limpia`

```bash
pytest
```
