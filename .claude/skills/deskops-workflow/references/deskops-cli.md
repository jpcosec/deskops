# deskops CLI reference

Los comandos vigentes de `deskops` con la descripción de una línea de `deskops --help` (`deskops <comando> --help` muestra los subcomandos y flags).

| Comando | Descripción |
|---|---|
| `deskops add atom` | Create one atom from its title and answer, refusing a repeated conversation reference. |
| `deskops add pill` | Create a pill artifact from its guidance fields, the work it belongs to (a task id or a drawer plan path) and how it ends (code, atom or delete). |
| `deskops add task` | Create a task on the board from its title, goal and scope. |
| `deskops add tasks` | Create several tasks from a YAML list of task-field mappings, all or none. |
| `deskops advance task` | Advance a task through its lifecycle, or take it back with back and a reason. |
| `deskops answer` | Answer a question; the answer is also added to its task's references. |
| `deskops ask` | Leave a question for a person on task without stopping the work; answer settles it. |
| `deskops atoms add-namespace` | Declare an atom tag namespace, with its meaning and use, in .sldb/store.yaml. |
| `deskops atoms citations` | Scan the code -> atom citations of the versioned files; --write records them in the graph. |
| `deskops atoms create` | Create one atom from a pill, graph finding, or diagram source, preserving provenance. |
| `deskops atoms delete` | Delete one atom after checking inbound references. |
| `deskops atoms merge` | Merge one source atom into an existing target atom, rewriting inbound references. |
| `deskops atoms validate` | Validate one atom (by selector) or every atom and related domain records. |
| `deskops bind pill` | Bind one pill to one task. |
| `deskops bootstrap` | Install or repair sldb and register the deskops models in the global store. |
| `deskops brief` | The brief an executor gets for a task, built from the task alone and writing nothing: the same text dispatch prepare puts in prompt.md, without run folder, branch or commit, plus a Validation section with only the task's commands (for coordinators outside deskops). |
| `deskops closeout commit` | Verify the task's declared evidence, then create the tool-made closing commit. |
| `deskops closeout defer` | Defer a task to the drawer in one commit, naming a reason and any refs. |
| `deskops closeout resolved-by` | Close a task whose work already entered the history, naming an ancestor commit and a test. |
| `deskops closeout retire` | Remove a task that was already resolved before the ritual lifecycle. |
| `deskops closeout supersede` | Close a task whose subject no longer exists, with a reason and a resolvable ref. |
| `deskops closeout verify` | Check declared closeout evidence, write evidence receipts, and print the report. |
| `deskops comment add` | Comment on a task: on the text quote selected in its field section, or on the whole task. |
| `deskops comment list` | List comments, oldest first, optionally only those of one task and/or one status. |
| `deskops comment resolve` | Mark one comment resolved. version is its revision as the caller read it (stale: refused). |
| `deskops config localize` | Move a dotted key from the versioned desk/config.json to the unversioned config.local.json (a machine path or a credential): it keeps working on this machine and leaves the history. |
| `deskops config set` | Set a dotted key (dispatch.roles.executor.harness) in desk/config.json, or with local in the unversioned desk/config.local.json (machine paths and credentials). The value is read as JSON when it parses, else as text. |
| `deskops config unset` | Remove a dotted key from desk/config.json (or with local from desk/config.local.json). |
| `deskops decide` | Record a light decision on task (a small ADR that does not go to the spec). |
| `deskops desk install` | Scaffold the minimal desk/ surface in a repository, without creating the store. |
| `deskops desk list` | List the desks of the registry of root (repos with a desk/tasks/Board.md) and which one is root. |
| `deskops desk prune` | Delete the execution documents that ended (receipts and runs of closed tasks, resolved comments) in one commit whose body names each file and why; --dry-run only lists them. Pills no open task uses are listed, never deleted. |
| `deskops desk update` | Report the desk/store divergence; --apply repairs the merge-driver setup. |
| `deskops dispatch prepare` | Prepare and commit the run folder (RunDoc, prompt, request) for the runtime to launch. |
| `deskops dispatch start` | Compatibility name: prepare the dispatch request (the runtime performs the launch). |
| `deskops dispatch status` | Read started.json/result.json and complete the RunDoc; without result it stays in_progress. |
| `deskops doctor` | Diagnose desk structure and documents; repair repairs what it can. |
| `deskops drawer remove` | Remove one drawer entry: a plan directory, an issue with its assets, or a file. |
| `deskops edit` | Edit one field of a document, validating the value against its type. |
| `deskops flow` | The desk lifecycle as BPMN 2.0 XML, drawn by specIR, with the open tasks per ritual. |
| `deskops init` | Initialize the desk at root (install-time: CLI only, never an MCP tool). |
| `deskops list atoms` | List atoms, optionally only those whose conversation reference belongs to conv. |
| `deskops list tasks` | List the tasks on the board, optionally only those carrying every given tag, and only those on one host (host:<value> tag; none for tasks without a host). |
| `deskops listen` | Run the hooks the store's writes fire: the models' hooks and the desk's anchor_hooks. |
| `deskops message ack` | Acknowledge one received message, deleting its note and recording the reason. |
| `deskops message list` | List received messages, newest first. |
| `deskops message read` | Read one received message. |
| `deskops message send` | Send a message to a project desk: the note is written and committed in the target checkout. |
| `deskops next` | Report the next action for a task without changing anything. |
| `deskops origin` | Where a task came from: the drawer document it was authored from, read from git at the commit its from_drawer pointer records (the document itself is deleted). |
| `deskops owner` | Print the id of the repo that owns a path or a topic. |
| `deskops promote inbox-to-drawer-task` | Turn one inbox note into a deferred drawer task candidate and delete the note. |
| `deskops repo register` | Register a repository in this desk's registry and track it in SLDB. |
| `deskops repo whoami` | Print or change the canonical project identity for the current repository. |
| `deskops review bundle` | Review a task with its full cold bundle (rituales, pills, átomos, files); engine as in preflight. |
| `deskops review dispose` | Write the verdict on one pending review receipt. |
| `deskops review doc` | Cold-review any store document (composed text plus its one-hop neighbours). |
| `deskops review node` | Review the nodes of a drawer dag.yaml (contract, neighbours, and gates). |
| `deskops review preflight` | Review a task from its TaskDoc alone (before dispatch). |
| `deskops review record` | Record a manual review receipt from operator evidence (no model call). |
| `deskops review status` | Compare current inputs with recorded review receipts without calling any model. |
| `deskops runs list` | List the run index of this checkout, newest first. |
| `deskops runs register` | Append one run launched outside dispatch to runs/subagents/index.jsonl. |
| `deskops schema` | The fields a task type adds on top of TaskDoc (name, type, description, enum, default). |
| `deskops show task` | Show one task by id, Tipo:id or unique prefix. |
| `deskops status` | Deprecated alias for doctor. |
| `deskops sync` | Report, without changing anything, the work not integrated and the desks behind on every machine of sync.hosts. |
| `deskops worktrees finish` | Merge and remove the worktrees of this repo that are done; without --apply only say which ones and why the others stay. |
| `deskops ui` | Serve the desk UI and the operations over HTTP on 127.0.0.1 until interrupted. |
| `deskops view` | Run a desk view for the desk UI: board, task, drawer, inbox or agents. |
