# MCP de deskops: herramientas de uso diario e instalación por stdio

El servidor es el de sldb con la extensión de deskops:

```bash
python -m sldb mcp --store <repo>/.sldb --extension deskops.surfaces.mcp_extension:register
```

Cada herramienta delega en la misma operación (`deskops.operations.DeskopsOperations`)
que usa el CLI escrito a mano — que se queda: `fastmcp generate-cli` da un cliente plano
`call-tool`, no un CLI humano (ver `docs/mcp-fastmcp.md`). Las lecturas devuelven datos
estructurados; las escrituras exigen el nivel 1 del operador (`--level` del servidor),
igual que las herramientas originales. Qué comandos cubre el MCP y cuáles quedan fuera
vive como dato en `deskops/surfaces/mcp_surface.py` (`MCP_SURFACE`), y
`tests/surfaces/test_mcp_cli_contract.py` hace fallar la suite si CLI y MCP se separan:
un comando nuevo sin clasificar, una herramienta diaria sin registrar o una registrada
sin comando.

## Instalación

```bash
deskops mcp install [--client claude-code] [--scope project|user] [--root <repo>] [--dry-run]
```

Registra por stdio el comando de arriba con `claude mcp add` (no `fastmcp install`, que
no pone stdio). Con `--dry-run` imprime el comando sin ejecutarlo.

`claude` se ejecuta en el repo de `--root`: con `--scope project` el registro queda en el
`.mcp.json` de ese repo y no toca la configuración del usuario; con `--scope user` va a
`~/.claude.json`. Un servidor de `.mcp.json` aparece en `claude mcp list` como *Pending
approval* hasta que se lo aprueba la primera vez que se abre `claude` en ese repo.
Comprobado el 2026-12-15 en un desk desechable: `claude mcp list` lo muestra, y el mismo
comando, hablado por stdio, entrega las 83 herramientas (`deskops_list_tasks` responde).

## Herramientas de uso diario (81)

Generada desde `MCP_SURFACE` (regenerar con el script de la cabecera de ese módulo).

Sonda (sin comando CLI): `deskops_probe_ping`, `deskops_probe_models`.

| Comando CLI | Herramienta(s) MCP |
|---|---|
| `deskops add atom` | `deskops_add_atom` |
| `deskops add board` | `deskops_add_board` |
| `deskops add inbox-note` | `deskops_add_inbox_note` |
| `deskops add pill` | `deskops_add_pill` |
| `deskops add ritual` | `deskops_add_ritual` |
| `deskops add step` | `deskops_add_step` |
| `deskops add task` | `deskops_add_task` |
| `deskops advance task` | `deskops_advance` |
| `deskops atoms citations` | `deskops_atoms_citations` |
| `deskops atoms create` | `deskops_atoms_create` |
| `deskops atoms crossroad` | `deskops_atoms_crossroad` |
| `deskops atoms delete` | `deskops_atoms_delete` |
| `deskops atoms list` | `deskops_list_atoms` |
| `deskops atoms merge` | `deskops_atoms_merge` |
| `deskops atoms proto` | `deskops_atoms_proto` |
| `deskops atoms show` | `deskops_show_atom` |
| `deskops atoms tree` | `deskops_atoms_tree` |
| `deskops atoms type` | `deskops_atoms_type_protoatom` |
| `deskops atoms validate` | `deskops_atoms_validate` |
| `deskops bind pill` | `deskops_bind_pill` |
| `deskops closeout commit` | `deskops_closeout_commit` |
| `deskops closeout defer` | `deskops_closeout_defer` |
| `deskops closeout resolved-by` | `deskops_closeout_resolved_by` |
| `deskops closeout retire` | `deskops_closeout_retire` |
| `deskops closeout supersede` | `deskops_closeout_supersede` |
| `deskops closeout verify` | `deskops_closeout_verify` |
| `deskops desk replace` | `deskops_desk_replace` |
| `deskops dispatch reap` | `deskops_dispatch_reap` |
| `deskops dispatch start` | `deskops_dispatch_prompt`, `deskops_dispatch_start` |
| `deskops doctor` | `deskops_doctor` |
| `deskops drawer remove` | `deskops_drawer_remove` |
| `deskops edit atom` | `deskops_edit_atom` |
| `deskops edit board` | `deskops_edit_board` |
| `deskops edit inbox-note` | `deskops_edit_inbox_note` |
| `deskops edit pill` | `deskops_edit_pill` |
| `deskops edit ritual` | `deskops_edit_ritual` |
| `deskops edit step` | `deskops_edit_step` |
| `deskops edit task` | `deskops_edit_task` |
| `deskops graph missing` | `deskops_graph_missing` |
| `deskops graph neighbors` | `deskops_graph_neighbors` |
| `deskops issue close` | `deskops_issue_close` |
| `deskops issue list` | `deskops_issue_list` |
| `deskops list atoms` | `deskops_list_atoms` |
| `deskops list boards` | `deskops_list_boards` |
| `deskops list inbox-notes` | `deskops_list_inbox_notes` |
| `deskops list pills` | `deskops_list_pills` |
| `deskops list reviews` | `deskops_list_reviews` |
| `deskops list rituals` | `deskops_list_rituals` |
| `deskops list steps` | `deskops_list_steps` |
| `deskops list tasks` | `deskops_list_tasks` |
| `deskops message ack` | `deskops_message_ack` |
| `deskops message list` | `deskops_message_list` |
| `deskops message read` | `deskops_message_read` |
| `deskops message send` | `deskops_message_send` |
| `deskops message wake` | `deskops_message_wake` |
| `deskops next` | `deskops_next` |
| `deskops promote inbox-to-drawer-task` | `deskops_promote_inbox_to_drawer_task` |
| `deskops queue add` | `deskops_queue_add` |
| `deskops queue list` | `deskops_queue_list` |
| `deskops retire` | `deskops_retire` |
| `deskops review bundle` | `deskops_review_bundle` |
| `deskops review dispose` | `deskops_review_dispose` |
| `deskops review doc` | `deskops_review_doc` |
| `deskops review node` | `deskops_review_node` |
| `deskops review preflight` | `deskops_review_preflight` |
| `deskops review record` | `deskops_review_record` |
| `deskops review status` | `deskops_review_status` |
| `deskops runs list` | `deskops_runs_list` |
| `deskops runs register` | `deskops_runs_register` |
| `deskops show atom` | `deskops_show_atom` |
| `deskops show board` | `deskops_show_board` |
| `deskops show inbox-note` | `deskops_show_inbox_note` |
| `deskops show pill` | `deskops_show_pill` |
| `deskops show review` | `deskops_show_review` |
| `deskops show ritual` | `deskops_show_ritual` |
| `deskops show step` | `deskops_show_step` |
| `deskops show task` | `deskops_show_task` |
| `deskops status` | `deskops_doctor` |
| `deskops view agents` | `deskops_view_agents` |
| `deskops view board` | `deskops_view_board` |
| `deskops view drawer` | `deskops_view_drawer` |
| `deskops view inbox` | `deskops_view_inbox` |
| `deskops view task` | `deskops_view_task` |

## Administración/instalación: fuera del MCP (52)

| Comando CLI | Motivo |
|---|---|
| `deskops about` | ayuda de primera-uso: texto fijo, no una operación sobre el desk |
| `deskops add faq-doc` | documentación de ayuda versionada, no uso diario sobre el desk |
| `deskops add materialization` | materializadores: contratos de materialización, configuración del desk |
| `deskops add repository` | registro de repos: el alta canónica es `repo register` |
| `deskops add role` | configuración: roles de runtime, no trabajo diario |
| `deskops add runtime-profile` | configuración: perfiles de runtime, no trabajo diario |
| `deskops atoms add-namespace` | administración del store: declara namespaces de tags |
| `deskops atoms reorganize` | mantenimiento: mueve átomos en masa a carpetas por eje |
| `deskops bootstrap` | instalación: registra los modelos en el store global antes de que exista un desk |
| `deskops config set` | configuración local de la máquina (desk/config.local.json) |
| `deskops desk install` | instalación: scaffold del desk en un repo nuevo |
| `deskops desk migrate` | migración: adopción de un desk legacy al layout vigente |
| `deskops desk update` | migración/mantenimiento: repara divergencias del desk contra sus modelos y store |
| `deskops drift check` | materializadores: detecta drift contra lo renderizado/instalado |
| `deskops edit faq-doc` | documentación de ayuda versionada, no uso diario sobre el desk |
| `deskops edit materialization` | materializadores: contratos de materialización, configuración del desk |
| `deskops edit repository` | registro de repos: identidad canónica del ecosistema |
| `deskops edit review` | los recibos de revisión se escriben vía `review record`/`dispose`, no editando a mano |
| `deskops edit role` | configuración: roles de runtime, no trabajo diario |
| `deskops edit runtime-profile` | configuración: perfiles de runtime, no trabajo diario |
| `deskops faq` | ayuda de primera-uso: consulta documentación, no el desk |
| `deskops graph build` | proceso: genera el artefacto snapshot del grafo (runtime) |
| `deskops graph reflect` | proceso: escribe el informe de auto-reflexión del grafo |
| `deskops init` | instalación: crea el store y el scaffold antes de que exista un desk servible |
| `deskops integrate` | proceso: corre gates en copia limpia e integra/pushea ramas |
| `deskops list faq-docs` | documentación de ayuda versionada, no uso diario sobre el desk |
| `deskops list materializations` | materializadores: contratos de materialización, configuración del desk |
| `deskops list repositories` | registro de repos: identidad canónica del ecosistema |
| `deskops list roles` | configuración: roles de runtime, no trabajo diario |
| `deskops list runtime-profiles` | configuración: perfiles de runtime, no trabajo diario |
| `deskops materialize` | materializadores: renderiza documentos fuente a archivos instalados |
| `deskops mcp install` | instalación: registra este mismo servidor MCP en el cliente |
| `deskops owner` | registro de repos: consulta al registro del ecosistema, no al desk |
| `deskops queue job set` | configuración de jobs en desk/config.json |
| `deskops queue run` | proceso: ejecuta jobs pesados del host hasta vaciar la cola |
| `deskops repo register` | registro de repos en el registro del ecosistema |
| `deskops repo remove` | registro de repos en el registro del ecosistema |
| `deskops repo whoami` | registro de repos: identidad canónica de la máquina |
| `deskops runtime attach` | proceso/infraestructura: espacio Herdr del desk |
| `deskops runtime init` | proceso/infraestructura: espacio Herdr del desk |
| `deskops runtime status` | proceso/infraestructura: espacio Herdr del desk |
| `deskops runtime stop` | proceso/infraestructura: espacio Herdr del desk |
| `deskops runtime supervise` | proceso/infraestructura: bloquea esperando el ciclo de un agente Herdr |
| `deskops runtime template` | materializadores: plantilla de agente Scion desde rol+perfil |
| `deskops runtime workers` | proceso/infraestructura: agentes Herdr vivos del host |
| `deskops show faq-doc` | documentación de ayuda versionada, no uso diario sobre el desk |
| `deskops show materialization` | materializadores: contratos de materialización, configuración del desk |
| `deskops show repository` | registro de repos: identidad canónica del ecosistema |
| `deskops show role` | configuración: roles de runtime, no trabajo diario |
| `deskops show runtime-profile` | configuración: perfiles de runtime, no trabajo diario |
| `deskops tags migrate` | migración: reescribe tags en todos los documentos |
| `deskops test targeted` | proceso: corre la suite afectada y deja recibo; es el pre-vuelo local de CI |
