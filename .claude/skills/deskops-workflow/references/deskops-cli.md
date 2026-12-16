# deskops CLI reference

<!-- Generado por `deskops skill build` desde el parser del CLI y MCP_SURFACE. No editar a mano. -->

Cada fila es un comando del parser (`deskops <comando> --help` muestra el detalle y los flags completos):
descripción de una línea, flags del subcomando y, para los de uso diario, la herramienta MCP equivalente.
Los marcados como administración quedan fuera del MCP (ver el motivo en `MCP_SURFACE`).

| Comando | Descripción | Flags principales | MCP |
|---|---|---|---|

| `deskops about` | Print a short overview of deskops and its first-use commands. | — | — administración: ayuda de primera-uso: texto fijo, no una operación sobre el desk |
| `deskops config` | Write desk configuration in desk/config.local.json (--local) or desk/config.json (--shared). | — | — grupo: requiere un subcomando |
| `deskops config set` | Set one dotted key in desk/config.local.json (--local) or desk/config.json (--shared), validated as a DeskConfig. | `--local` `--shared` `--root` | — administración: configuración local de la máquina (desk/config.local.json) |
| `deskops doctor` | Detect and repair common broken desk states safely. | `--root` `--repair` | `deskops_doctor` |
| `deskops status` | Deprecated alias for deskops doctor. | `--root` | `deskops_doctor` |
| `deskops faq` | Browse the first-use FAQ by question. | `--format` `--faq-path` | — administración: ayuda de primera-uso: consulta documentación, no el desk |
| `deskops bootstrap` | Install or repair sldb and register deskops models in the global store. | — | — administración: instalación: registra los modelos en el store global antes de que exista un desk |
| `deskops init` | Initialize a local .sldb store and scaffold desk/ if needed. | `--id` | — administración: instalación: crea el store y el scaffold antes de que exista un desk servible |
| `deskops message` | Send, list, read, or acknowledge cross-desk messages. | — | — grupo: requiere un subcomando |
| `deskops message send` | Send a message to a project desk. | `--title` `--kind` `--to` `--conv` `--from` `--root` `--desk-root` `--store` `--pythonpath` `--format` | `deskops_message_send` |
| `deskops message wake` | Wake the desk's scion identity for a note (exit 3 when the memory gate blocks). | `--note` `--root` `--desk-root` `--store` `--repo` `--pythonpath` `--format` | `deskops_message_wake` |
| `deskops message list` | List received messages. | `--root` `--desk-root` `--store` `--repo` `--pythonpath` `--format` `--limit` | `deskops_message_list` |
| `deskops message read` | Read one received message. | `--root` `--desk-root` `--store` `--repo` `--pythonpath` `--format` | `deskops_message_read` |
| `deskops message ack` | Acknowledge one received message, deleting its note. | `--reason` `--root` `--desk-root` `--store` `--repo` `--pythonpath` `--format` | `deskops_message_ack` |
| `deskops queue` | Enqueue and run heavy host jobs from the repo's runs/queue. | — | — grupo: requiere un subcomando |
| `deskops queue add` | Enqueue one job of a kind declared in queue_jobs. | `--task` `--transition` `--root` | `deskops_queue_add` |
| `deskops queue run` | Run at most one pending job (all of them with --all). | `--all` `--root` | — administración: proceso: ejecuta jobs pesados del host hasta vaciar la cola |
| `deskops queue job` | Edit a queue_jobs entry in desk/config.json; an undeclared kind is created. | — | — grupo: requiere un subcomando |
| `deskops queue job set` | Set one field (run, timeout, retry_exit_codes) of a queue job in desk/config.json; an undeclared kind is created and validated as a whole. | `--root` | — administración: configuración de jobs en desk/config.json |
| `deskops queue list` | List queued jobs grouped by state. | `--root` `--format` | `deskops_queue_list` |
| `deskops dispatch` | Launch and reap the executor and tester of one task (scion or paseo). | — | — grupo: requiere un subcomando |
| `deskops dispatch start` | Launch the executor or tester of a task through its runtime (scion or paseo). | `--task` `--only-prompt` `--root` | `deskops_dispatch_prompt`, `deskops_dispatch_start` |
| `deskops dispatch reap` | Stop and delete the finished agents of a task. | `--task` `--root` | `deskops_dispatch_reap` |
| `deskops runs` | Register runs launched outside dispatch and list the run index. | — | — grupo: requiere un subcomando |
| `deskops runs register` | Append one run launched outside dispatch to runs/subagents/index.jsonl. | `--task` `--run-dir` `--run-id` `--mode` `--host` `--outcome` `--started-at` `--root` `--format` | `deskops_runs_register` |
| `deskops runs list` | List the run index of this checkout, newest first. | `--task` `--host` `--root` `--format` | `deskops_runs_list` |
| `deskops test` | Run only the tests that cover what changed (the step before CI). | — | — grupo: requiere un subcomando |
| `deskops test targeted` | Select by git diff/status the tests of what changed, run them, and leave a receipt. | `--base` `--task` `--receipt-dir` `--dry-run` `--python` `--root` `--format` | — administración: proceso: corre la suite afectada y deja recibo; es el pre-vuelo local de CI |
| `deskops integrate` | Run the gates of a closed task, or of every closed task in a Board phase (--phase), in a clean copy and push. | `--task` `--task-from-env` `--phase` `--dry-run` `--root` | — administración: proceso: corre gates en copia limpia e integra/pushea ramas |
| `deskops mcp` | Install the deskops MCP server into a client (stdio, via claude mcp add). | — | — grupo: requiere un subcomando |
| `deskops mcp install` | Register the stdio python -m sldb mcp server (deskops extension) in the client; --dry-run only prints the command. | `--root` `--client` `--scope` `--dry-run` | — administración: instalación: registra este mismo servidor MCP en el cliente |
| `deskops skill` | Regenerate the deskops-workflow skill's CLI reference from the parser. | — | — grupo: requiere un subcomando |
| `deskops skill build` | Write .claude/skills/deskops-workflow/references/deskops-cli.md from the CLI parser and MCP_SURFACE; nothing in that file is hand-written. | `--root` | — administración: administración: regenera la referencia CLI de la skill desde el parser |
| `deskops review` | Run and dispose cold context reviews (node, doc, preflight, bundle, status, dispose). | — | — grupo: requiere un subcomando |
| `deskops review node` | Review the nodes of a drawer dag.yaml (contract, neighbours, and gates). | `--root` `--engine` `--max-attempts` `--force` `--reason` `--timeout` `--run` `--format` | `deskops_review_node` |
| `deskops review doc` | Cold-review any store document (composed text plus its one-hop neighbours). | `--root` `--store` `--engine` `--max-attempts` `--force` `--reason` `--timeout` `--run` `--format` | `deskops_review_doc` |
| `deskops review preflight` | Review a task from its TaskDoc alone (before dispatch). | `--root` `--engine` `--max-attempts` `--force` `--reason` `--timeout` `--run` `--format` | `deskops_review_preflight` |
| `deskops review bundle` | Review a task with its full cold bundle (routed rituals, pills, atoms, files). | `--root` `--engine` `--max-attempts` `--force` `--reason` `--timeout` `--run` `--format` | `deskops_review_bundle` |
| `deskops review status` | Compare current inputs with recorded reviews without calling the model. | `--root` `--format` | `deskops_review_status` |
| `deskops review dispose` | Write the verdict on one pending review receipt. | `--verdict` `--reason` `--root` `--format` | `deskops_review_dispose` |
| `deskops review record` | Record a reproduction, goldens, owner, preflight, or bundle receipt from operator evidence (no model call). | `--kind` `--evidence` `--reason` `--operator` `--root` `--format` | `deskops_review_record` |
| `deskops promote` | Promote inbox notes into loose drawer candidates. Drawer items become tasks only by authoring them with deskops add task. | — | — grupo: requiere un subcomando |
| `deskops promote inbox-to-drawer-task` | Promote one inbox note into a deferred drawer task candidate. Warning: this deletes the source note, and it is not the path for notes that are work. A note that is work becomes a task with deskops add task, with references to the note, and then deskops message ack <note>. | `--root` `--title` | `deskops_promote_inbox_to_drawer_task` |
| `deskops drawer` | Manage deferred drawer entries. | — | — grupo: requiere un subcomando |
| `deskops drawer remove` | Remove one drawer entry (a file, an issue with its assets, or a whole plan directory), its tracking, and its bullets on the drawer board. | `--root` `--force` `--reason` `--ref` | `deskops_drawer_remove` |
| `deskops retire` | Retire one obsolete desk document that has no dedicated verb, with its reason and refs. | `--root` `--reason` `--ref` `--force` | `deskops_retire` |
| `deskops issue` | Close and list desk issues. | — | — grupo: requiere un subcomando |
| `deskops issue close` | Close one issue with its reason, keeping the file as the trace. | `--reason` `--ref` `--root` `--force` | `deskops_issue_close` |
| `deskops issue list` | List desk issues with id, status and title. | `--root` `--status` | `deskops_issue_list` |
| `deskops add` | Create desk workflow artifacts from modeled templates. | — | — grupo: requiere un subcomando |
| `deskops add task` | Create an actionable task bundle. | `--from-yaml` `--root` `--title` `--why` `--goal` `--scope` `--implementation-path` `--done-when` `--from-drawer` `--validation` `--depends-on` `--task-type` `--evidence` `--inherits-from` `--atom` `--inherit-acceptance-context` `--pointers` | `deskops_add_task` |
| `deskops add pill` | Create a pill artifact. | `--root` `--from-yaml` `--title` `--summary` `--tags` `--what` `--why` `--when` `--where` `--how` `--how-not` `--pointers` | `deskops_add_pill` |
| `deskops add ritual` | Create a ritual artifact. | `--root` `--from-yaml` `--title` `--summary` `--tags` `--purpose` `--trigger` `--preconditions` `--steps` `--next-actions` `--advance-when` `--validation` `--failure-modes` `--completion` | `deskops_add_ritual` |
| `deskops add board` | Create a board artifact. | `--root` `--from-yaml` `--title` `--summary` `--tags` `--scope` `--purpose` `--tasks` `--pills` `--rituals` `--phases` `--notes` | `deskops_add_board` |
| `deskops add atom` | Create an atom artifact. | `--root` `--from-yaml` `--atom-type` `--title` `--five-wh-one-plus` `--answer` `--tags` `--provenance` `--conversation-ref` `--conv` `--pointers` `--status` `--decided-on` `--decided-by` `--context` `--consequences` `--alternatives` `--supersedes` `--partial-supersedes` `--superseded-section` `--references` | `deskops_add_atom` |
| `deskops add materialization` | Create a materialization artifact. | `--root` `--from-yaml` `--title` `--source-atoms` `--target-kind` `--target-identity` `--intent` `--validation` `--tags` `--provenance` | — administración: materializadores: contratos de materialización, configuración del desk |
| `deskops add repository` | Create a local repository artifact doc; use 'deskops repo register' for canonical ecosystem registration. | `--root` `--from-yaml` `--name` `--path` `--status` `--description` `--tags` `--owns-paths` `--owns-topics` | — administración: registro de repos: el alta canónica es repo register |
| `deskops add inbox-note` | Create an inbox-note artifact. | `--root` `--from-yaml` `--kind` `--sender-project` `--target-project` `--created-at` `--status` `--acknowledged-by` `--acknowledged-at` `--ack-reason` `--conversation-ref` `--conv` `--title` `--body` | `deskops_add_inbox_note` |
| `deskops add faq-doc` | Create a faq-doc artifact. | `--root` `--from-yaml` `--title` `--body` | — administración: documentación de ayuda versionada, no uso diario sobre el desk |
| `deskops add step` | Create a step artifact. | `--root` `--from-yaml` `--title` `--action` `--outcome` `--tags` | `deskops_add_step` |
| `deskops add role` | Create a role artifact. | `--root` `--from-yaml` `--name` `--description` `--kind` `--model` `--fallback-models` `--tools` `--system-prompt-mode` `--inherit-project-context` `--inherit-skills` `--default-context` `--body` | — administración: configuración: roles de runtime, no trabajo diario |
| `deskops add runtime-profile` | Create a runtime-profile artifact. | `--root` `--from-yaml` `--title` `--status` `--summary` `--tags` `--kind` `--binary` `--model-flag` `--fallback-models-flag` `--fallback-models-join` `--tools-flag` `--tools-join` `--system-prompt-flag` `--system-prompt-delivery` `--system-prompt` `--session-flag` `--extra-args` `--unsupported-role-fields` `--notes` | — administración: configuración: perfiles de runtime, no trabajo diario |
| `deskops edit` | Update one field on a modeled desk artifact. | — | — grupo: requiere un subcomando |
| `deskops edit task` | Edit one task field. | `--root` | `deskops_edit_task` |
| `deskops edit pill` | Edit one pill field. | `--root` | `deskops_edit_pill` |
| `deskops edit ritual` | Edit one ritual field. | `--root` | `deskops_edit_ritual` |
| `deskops edit board` | Edit one board field. | `--root` | `deskops_edit_board` |
| `deskops edit atom` | Edit one atom field. | `--root` | `deskops_edit_atom` |
| `deskops edit materialization` | Edit one materialization field. | `--root` | — administración: materializadores: contratos de materialización, configuración del desk |
| `deskops edit repository` | Edit one repository field. | `--root` | — administración: registro de repos: identidad canónica del ecosistema |
| `deskops edit review` | Edit one review field. | `--root` | — administración: los recibos de revisión se escriben vía review record/dispose, no editando a mano |
| `deskops edit inbox-note` | Edit one inbox-note field. | `--root` | `deskops_edit_inbox_note` |
| `deskops edit faq-doc` | Edit one faq-doc field. | `--root` | — administración: documentación de ayuda versionada, no uso diario sobre el desk |
| `deskops edit step` | Edit one step field. | `--root` | `deskops_edit_step` |
| `deskops edit role` | Edit one role field. | `--root` | — administración: configuración: roles de runtime, no trabajo diario |
| `deskops edit runtime-profile` | Edit one runtime-profile field. | `--root` | — administración: configuración: perfiles de runtime, no trabajo diario |
| `deskops bind` | Bind workflow context artifacts to tasks. | — | — grupo: requiere un subcomando |
| `deskops bind pill` | Bind one pill to one task. | `--root` | `deskops_bind_pill` |
| `deskops next` | Show the next valid workflow action for a task without mutating it. | `--root` `--diagram` `--why` `--host` `--tag` | `deskops_next` |
| `deskops list` | List desk workflow artifacts. | — | — grupo: requiere un subcomando |
| `deskops list tasks` | List actionable tasks. | `--root` `--include-repos` `--host` `--tag` `--format` | `deskops_list_tasks` |
| `deskops list pills` | List pills. | `--root` `--format` | `deskops_list_pills` |
| `deskops list rituals` | List rituals. | `--root` `--format` | `deskops_list_rituals` |
| `deskops list boards` | List boards. | `--root` `--format` | `deskops_list_boards` |
| `deskops list atoms` | List atoms. | `--root` `--axis-value` `--conv` `--type` `--all` `--format` | `deskops_list_atoms` |
| `deskops list materializations` | List materializations. | `--root` `--format` | — administración: materializadores: contratos de materialización, configuración del desk |
| `deskops list repositories` | List repositories. | `--root` `--format` | — administración: registro de repos: identidad canónica del ecosistema |
| `deskops list reviews` | List reviews. | `--root` `--format` | `deskops_list_reviews` |
| `deskops list inbox-notes` | List inbox-notes. | `--root` `--format` | `deskops_list_inbox_notes` |
| `deskops list faq-docs` | List faq-docs. | `--root` `--format` | — administración: documentación de ayuda versionada, no uso diario sobre el desk |
| `deskops list steps` | List steps. | `--root` `--format` | `deskops_list_steps` |
| `deskops list roles` | List roles. | `--root` `--format` | — administración: configuración: roles de runtime, no trabajo diario |
| `deskops list runtime-profiles` | List runtime-profiles. | `--root` `--format` | — administración: configuración: perfiles de runtime, no trabajo diario |
| `deskops show` | Show one desk workflow artifact by selector. | — | — grupo: requiere un subcomando |
| `deskops show task` | Show one actionable task by selector. | `--root` `--format` | `deskops_show_task` |
| `deskops show pill` | Show one pill by selector. | `--root` `--format` | `deskops_show_pill` |
| `deskops show ritual` | Show one ritual by selector. | `--root` `--format` | `deskops_show_ritual` |
| `deskops show board` | Show one board by selector. | `--root` `--format` | `deskops_show_board` |
| `deskops show atom` | Show one atom by selector. | `--root` `--format` | `deskops_show_atom` |
| `deskops show materialization` | Show one materialization by selector. | `--root` `--format` | — administración: materializadores: contratos de materialización, configuración del desk |
| `deskops show repository` | Show one repository by selector. | `--root` `--format` | — administración: registro de repos: identidad canónica del ecosistema |
| `deskops show review` | Show one review by selector. | `--root` `--format` | `deskops_show_review` |
| `deskops show inbox-note` | Show one inbox-note by selector. | `--root` `--format` | `deskops_show_inbox_note` |
| `deskops show faq-doc` | Show one faq-doc by selector. | `--root` `--format` | — administración: documentación de ayuda versionada, no uso diario sobre el desk |
| `deskops show step` | Show one step by selector. | `--root` `--format` | `deskops_show_step` |
| `deskops show role` | Show one role by selector. | `--root` `--format` | — administración: configuración: roles de runtime, no trabajo diario |
| `deskops show runtime-profile` | Show one runtime-profile by selector. | `--root` `--format` | — administración: configuración: perfiles de runtime, no trabajo diario |
| `deskops advance` | Advance an operational artifact through the desk's lifecycle graph. | — | — grupo: requiere un subcomando |
| `deskops advance task` | Advance one actionable task through the desk's lifecycle graph. | `--back` `--reason` `--root` | `deskops_advance` |
| `deskops repo` | Repository registration and discovery. | — | — grupo: requiere un subcomando |
| `deskops repo register` | Canonically register a repository in the ecosystem registry and track it in SLDB. | `--path` `--id` `--description` `--tags` `--owns-paths` `--owns-topics` `--store` `--pythonpath` | — administración: registro de repos en el registro del ecosistema |
| `deskops repo whoami` | Print the canonical project identity for the current repository. | `--root` `--store` `--set` | — administración: registro de repos: identidad canónica de la máquina |
| `deskops repo remove` | Remove a repository from the ecosystem registry so it can be registered again. | `--root` `--store` | — administración: registro de repos en el registro del ecosistema |
| `deskops owner` | Print the id of the repo that owns a path or a topic. | `--root` | — administración: registro de repos: consulta al registro del ecosistema, no al desk |
| `deskops desk` | Desk workspace management. | — | — grupo: requiere un subcomando |
| `deskops desk install` | Scaffold a minimal local desk/ surface in a repo. | — | — administración: instalación: scaffold del desk en un repo nuevo |
| `deskops desk migrate` | Adopt a legacy or partial desk into the current non-destructive workspace contract. | `--root` | — administración: migración: adopción de un desk legacy al layout vigente |
| `deskops desk replace` | Replace an exact substring in one desk file that has no modeled edit verb. | `--root` `--old` `--new` `--count` | `deskops_desk_replace` |
| `deskops desk update` | Report and repair divergence between the current desk, its models, and its store. | `--root` `--apply` `--only` | — administración: migración/mantenimiento: repara divergencias del desk contra sus modelos y store |
| `deskops atoms` | Atom model and namespace management. | — | — grupo: requiere un subcomando |
| `deskops atoms add-namespace` | Declare an atom tag namespace, with its meaning and use, in .sldb/store.yaml. | `--root` `--meaning` `--use-when` `--do-not-use-when` `--example` | — administración: administración del store: declara namespaces de tags |
| `deskops atoms list` | Deprecated alias for deskops list atoms; list all atoms. | `--root` `--axis-value` `--format` | `deskops_list_atoms` |
| `deskops atoms reorganize` | Move atoms into folders derived from the configured atom_folder_axis tag namespace. Idempotent. | `--root` `--dry-run` | — administración: mantenimiento: mueve átomos en masa a carpetas por eje |
| `deskops atoms show` | Deprecated alias for deskops show atom; show an atom. | `--root` `--format` | `deskops_show_atom` |
| `deskops atoms validate` | Validate one atom or all atoms for lifecycle safety checks. | `--all` `--root` | `deskops_atoms_validate` |
| `deskops atoms create` | Create one atom from a pill, graph finding, or diagram source while preserving exact provenance. | `--five-wh-one-plus` `--title` `--tag` `--from-pill` `--from-graph` `--from-diagram` `--graph` `--root` | `deskops_atoms_create` |
| `deskops atoms delete` | Delete one atom after checking inbound references. | `--root` `--force` `--reason` `--ref` | `deskops_atoms_delete` |
| `deskops atoms merge` | Merge one source atom into an existing target atom while rewriting inbound references. | `--into` `--root` `--force` | `deskops_atoms_merge` |
| `deskops atoms crossroad` | Write the crossroad of a domain path: the mandatory parent that describes what hangs below it. | `--title` `--content` `--root` | `deskops_atoms_crossroad` |
| `deskops atoms proto` | Create a protoatom: a free atom with a title, content and tags. | `--title` `--content` `--tag` `--root` | `deskops_atoms_proto` |
| `deskops atoms type` | Type a protoatom into another sldb model, keeping the protoatom as a redirect stub. | `--model` `--id` `--content-field` `--data` `--root` | `deskops_atoms_type_protoatom` |
| `deskops atoms tree` | Show the domain tree: crossroads and the documents hanging from them. | `--root` `--format` | `deskops_atoms_tree` |
| `deskops atoms citations` | Scan the code -> atom citations of the versioned files: report broken citations and atoms no file cites, and record them in the graph. | `--root` `--check` `--write` | `deskops_atoms_citations` |
| `deskops graph` | Build and inspect deskops KGDB graph runtime outputs. | — | — grupo: requiere un subcomando |
| `deskops graph build` | Build the KGDB graph snapshot runtime artifact. | `--root` `--output` | — administración: proceso: genera el artefacto snapshot del grafo (runtime) |
| `deskops graph neighbors` | Show incoming and outgoing neighbors for one graph node. | `--root` `--graph` | `deskops_graph_neighbors` |
| `deskops graph missing` | Report missing graph targets and dangling declared references. | `--root` `--graph` | `deskops_graph_missing` |
| `deskops graph reflect` | Write review-only self-reflection findings for a graph snapshot. | `--root` `--graph` | — administración: proceso: escribe el informe de auto-reflexión del grafo |
| `deskops materialize` | Render tracked desk role prompts into installed pi-agent files, or one atom.adr as Markdown (--adr). | `--root` `--out` `--adr` | — administración: materializadores: renderiza documentos fuente a archivos instalados |
| `deskops tags` | Keep the desk's documents on one semantic tag vocabulary. | — | — grupo: requiere un subcomando |
| `deskops tags migrate` | Drop from every document the tags its model already says, repeats and class names (dry run unless --apply). | `--root` `--apply` | — administración: migración: reescribe tags en todos los documentos |
| `deskops drift` | Check for role-agent drift between tracked role docs and installed agent files. | — | — grupo: requiere un subcomando |
| `deskops drift check` | Compare rendered role-agent output to installed files. | `--root` `--out` | — administración: materializadores: detecta drift contra lo renderizado/instalado |
| `deskops closeout` | Workflow closeout operations. | — | — grupo: requiere un subcomando |
| `deskops closeout commit` | Verify the task's declared closeout evidence, then create the tool-made closing commit, linked to a run evidence directory or marked manual. | `--root` `--run-dir` `--no-run` `--reason` `--task` `-m` `--message` `--paths` `--run-id` `--session` | `deskops_closeout_commit` |
| `deskops closeout supersede` | Close a task whose subject no longer exists, naming a reason and a resolvable ref. | `--root` `--task` `--reason` `--ref` | `deskops_closeout_supersede` |
| `deskops closeout defer` | Defer a task to the drawer in one commit, naming a reason and any refs. | `--root` `--task` `--reason` `--ref` `-m` `--message` `--paths` | `deskops_closeout_defer` |
| `deskops closeout retire` | Remove a task that was already resolved before the ritual lifecycle. | `--root` `--task` `--reason` `--ref` | `deskops_closeout_retire` |
| `deskops closeout resolved-by` | Close a task whose work already entered the history, naming an ancestor commit and a test. | `--root` `--task` `--reason` `--ref` `--test` `--validation` `--authorized-by` `-m` `--message` `--paths` | `deskops_closeout_resolved_by` |
| `deskops closeout verify` | Check the closeout evidence the task declared and write its evidence receipts, without committing them; print a structured report. | `--root` `--task` `--run-dir` | `deskops_closeout_verify` |
| `deskops view` | Read-only views of this desk for the deskops UI (contract: docs/deskops-ui.md). | — | — grupo: requiere un subcomando |
| `deskops view board` | Board view: one column per lifecycle node with task cards, gates, closeout evidence, pills and atoms. | `--root` `--format` | `deskops_view_board` |
| `deskops view task` | Task view: the board card plus the TaskDoc sections, next actions and the advance revision. | `--root` `--format` | `deskops_view_task` |
| `deskops view drawer` | Drawer view: deferred tasks in desk/drawer/tasks with excerpt and the add task --from-drawer command. | `--root` `--format` | `deskops_view_drawer` |
| `deskops view inbox` | Inbox view: notes in desk/inbox with sender, target, date, ack state and body. | `--root` `--format` | `deskops_view_inbox` |
| `deskops view agents` | Agents view: live Herdr workers and the latest runs of runs/subagents/index.jsonl. | `--root` `--herdr` `--runs` `--format` | `deskops_view_agents` |
| `deskops runtime` | Manage the live Herdr runtime for this DeskOps desk. | — | — grupo: requiere un subcomando |
| `deskops runtime init` | Initialize or reuse this desk's Herdr Space. | `--root` `--agents` `--herdr` | — administración: proceso/infraestructura: espacio Herdr del desk |
| `deskops runtime status` | Show this desk's Herdr Space. | `--root` `--herdr` | — administración: proceso/infraestructura: espacio Herdr del desk |
| `deskops runtime attach` | Focus this desk's Herdr Space. | `--root` `--herdr` | — administración: proceso/infraestructura: espacio Herdr del desk |
| `deskops runtime stop` | Close this desk's Herdr Space. | `--root` `--herdr` | — administración: proceso/infraestructura: espacio Herdr del desk |
| `deskops runtime workers` | List live Herdr agents across all workspaces on this machine. | `--root` `--herdr` `--format` | — administración: proceso/infraestructura: agentes Herdr vivos del host |
| `deskops runtime supervise` | Block on one agent's Herdr lifecycle and report blocked/done settles without advancing the desk. | `--root` `--herdr` `--max-iterations` `--read-lines` `--timeout-ms` | — administración: proceso/infraestructura: bloquea esperando el ciclo de un agente Herdr |
| `deskops runtime template` | Materialize a RoleDoc + RuntimeProfileDoc as a Scion agent template (scion-agent.yaml, system-prompt.md, agents.md). | `--root` `--harness` `--out` `--model-alias` `--harness-auth` `--task-repo` `--executor-role` `--tester-role` `--mode` `--context-file` `--task` `--agent` `--task-root` `--run-dir` | — administración: materializadores: plantilla de agente Scion desde rol+perfil |

Regenerar tras cambiar el CLI: `deskops skill build --root .` (corre sobre este repo).
