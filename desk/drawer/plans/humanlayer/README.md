# Análisis de humanlayer para deskops

Repo: `/tmp/ext-hl/repo` (commit `08f6748f`, 2026-12-06, Apache 2.0, ver `LICENSE` y `NOTICE`). Solo lectura; nada ejecutado.
Rutas relativas a esa raíz salvo que se diga otra cosa. Lo que no pude confirmar en el código se marca "no verificado".

Contexto: HumanLayer es un monorepo Bun/Turborepo (`README.md`) que corre agentes de código en máquinas del usuario y deja a un equipo dirigirlos desde una app web/escritorio. Postgres (drizzle) sincronizado a los clientes con Electric (`apps/riptide-electric-proxy`), API oRPC (`apps/riptide-api`, `contracts/riptide-api-contract`), un daemon por host (`apps/riptide-daemon`). El 22-nov-2026 anuncian el cierre del Cloud ("HumanLayer joins Factory", `apps/docs/release-notes.md`, 0.203.0): el código queda como referencia, útil para copiar ideas con licencia clara.

---

## 1. Ontología

### 1.1 Entidades, campos, estados y relaciones

Todas las tablas están en `packages/db/src/tables/*.ts`. Casi todas llevan `organization_id`, `resource_owner_user_id`, `created_at/updated_at` (ms epoch bigint), id uuidv7.

| Entidad | Ruta | Campos principales | Estados / relaciones |
|---|---|---|---|
| Organización | `tables/organizations.ts` | name, workos_organization_id, stripe_customer_id, eula_accepted_* | raíz de tenant; `organization-settings.ts`, `teams.ts` (team → org) |
| Proyecto | `tables/projects.ts` | name, description, private, `repositories` (jsonb), archived, team_id | project → org/team |
| Workspace | `tables/workspaces.ts` | name, description, `repositories` (jsonb), archived, project_id | workspace → project |
| **Task** | `tables/tasks.ts` | name, slug, archived, `is_draft`, `workflow_type` (rpi, outline_only, prd_tdd, oneshot, freeform; `packages/schemas/src/effect/taskconfiguration/task-configuration.ts`), `worktree_timing` (now/later/never), 5 banderas `auto_advance_*` (preguntas→investigación→diseño→plan→worktree→implementación→PR), ticket_id/url/provider (linear/jira/github), setup_status (pending/in_progress/completed/failed), workspace_spec/workspace_state (jsonb), slack_notifications_muted | task → project, workspace, team. Unique (org, id). Un task agrupa N sesiones, N artefactos, N comentarios, N diffs. **No tiene campo de estado propio**: el estado se agrega desde sus sesiones (`TaskStatus` en `packages/ui/src/components/sidebar/types.ts`: needs_approval, failed, lost, running, pending, interrupt_requested, has_next_step, idle; función `aggregateTaskStatus` en `apps/riptide-ui/src/lib/taskStatus`) |
| Task launch | `tables/task-launches.ts` | task_id, first_session_id, launch_transaction_id | registro inmutable de qué sesión originó el task |
| **Session** | `tables/sessions.ts` | task_id, forked_from_session_id, handoff_source_session_id, coding_agent, host_id, working_directory, model, effort, provider, title, summary, status, last_activity_at, num_events, context_window_tokens/limit, is_compacting, total_cost_usd, model_usage, error_message/error_reason, permissions_mode (default/accept_edits/auto/bypass), labels (jsonb `{name,title}`: la fase), next_step_suggestions, structured_summary, archived, multiplayer_prompting_* | Estados (`packages/schemas/src/effect/session/session-status.ts`): ready_for_launch, waiting_for_workspace, draft, launching, running, failed, ready_for_input, needs_approval, waiting_for_usage_limit, interrupt_requested, interrupted, resuming, lost. Sesión → task (set null al borrar). Fork y handoff son auto-relaciones. "Sesión perdida" = sin actividad (índice `sessions_lost_candidates_idx`) |
| Conversation event | `tables/conversation-events.ts` | session_id, event_type (message/tool_call/tool_result/thinking/system), role, content, tool_name, tool_input_json, parent_tool_use_id, approval_status/approval_id, tokens | log de la conversación |
| Queued message | `tables/queued-messages.ts` | session_id, content, status (pending/delivered), deliver_on_interrupt, author | mensajes encolados para una sesión ocupada |
| **Approval** (permiso) | `tables/approvals.ts` | session_id, task_id, tool_use_id, tool_name, tool_input, status (pending/approved/denied), approved_by_user_id, responded_at, suggestions / applied_suggestions (`zodschemas/permission-update.ts`), comment, agent_id | approval → session; mueve la sesión a needs_approval |
| **Artifact** | `tables/artifacts.ts` | task_id (sin FK, sobrevive al task), file_name, content, content_hash, **frontmatter jsonb** (parseado por el daemon), share_key, share_enabled, public_permission (off/view/comment: `artifact-public-permission.ts`), is_deleted (tombstone), storage_type (postgres/S3), content_type, file_size | unique (task_id, file_name). Es un archivo del directorio del task (`.humanlayer/tasks/<slug>/`, `apps/docs/explanation/tasks.md`) sincronizado en la nube |
| **Artifact version** | `tables/artifact-versions.ts` | artifact_id, version_number, content, content_hash, created_by | inmutable, unique (artifact, n) |
| **Artifact comment** | `tables/artifact-comments.ts` | task_id, artifact_id, `reply_to_comment_id` (hilo plano: raíz + respuestas), content_text/json, **anchor_json** (v2), `commented_upon_block_text` + `previous_block_text` + `next_block_text` (ancla legada V1), `created_at_artifact_version_id`, **kind** (comment/deletion/approval: `zodschemas/artifact-comment-kind.ts`), is_resolved, resolved_by_user_id, is_deleted (soft), created_by_agent, autor usuario o anónimo (check "exactamente un autor") | el estado de un hilo es el `is_resolved` de su raíz; resolver cascadea a las respuestas (`packages/ui/src/artifact-viewer-v2/comments/resolution.ts`) |
| Anónimo comentarista | `tables/artifact-comments.ts` (`anonymousArtifactCommenters`) | artifact_id, display_name, email | para enlaces públicos |
| **Ancla de comentario (artefacto)** | `zodschemas/artifact-comment-anchor.ts`, `packages/ui/src/artifact-viewer-v2/anchor/types.ts` | `{v:2, scope: block\|range, selectedText, start, end}`; cada punto = `{blockType, blockText, previousBlockText, nextBlockText, offset}` | resolución en `anchor/resolve.ts`: pasada exacta, pasada normalizada (espacios), si no, **Outdated** (el hilo se ve con etiqueta, sin resaltado; hay pista aproximada por el bloque vecino, `ApproximateAnchorHint`) |
| **Diff comment** | `tables/diff-comments.ts` | task_id, reply_to_comment_id, content_text/json, anchor_json, is_resolved, is_deleted, created_by_agent | ancla (`zodschemas/diff-comment-anchor.ts`): `{v:1, repoId, path, patchHash, sourceVersionId?, selectedDiff (máx 8192, prefijos ' ', '-', '+'), start/end {side: old\|new, line}}`; `selectedDiff` es "registro de lo que vio el revisor" y no sigue cambios posteriores |
| Diff (task) | `packages/session-sdk-diffs/src/rows.ts`, `packages/streams/src/diff.ts` | TaskDiffFileRow (id `task:repo:path`, changeType modified/added/deleted/renamed, additions, deletions, binary, generated, patchHash, patchOmittedReason) y TaskDiffPatchRow (clave = sha256 del parche) | se publican como streams, no tablas. Marcas de "revisado" por archivo: store local `taskDiffReviewMarksStore` (cliente), no en la base (no verificado que se sincronice) |
| Commit (ledger) | `tables/commits.ts` | commit_sha, parent_shas, branch, repo_full_name, subject, body, author_*, numstat por archivo (con `changeId` por archivo), atribución `confirmed` (trailer de sesión) / `inferred` (coincidencia de líneas) / `human` | insert-only, idempotente por (org, sha); session_id y task_id con set null |
| Pull request | `tables/pull-requests.ts`, `tables/pull-request-sessions.ts` | repo_full_name, number, state, is_draft, head/base_ref, mergeable, review_decision, unresolved/resolved_thread_count, atribución (task/session/user, `attribution_method`) | PR ↔ sesiones (N:M) con fuerza del vínculo `observed` < `committed` |
| Host / daemon | `tables/online-hosts.ts`, `tables/host-aliases.ts` | host_id, host_name, status online, daemon_version, capabilities[], supported_models, machine (hardware/OS), stats (carga), coding_agent_usage_limits, ephemeral, update_requested_version/update_state | heartbeat (`contracts/riptide-api-contract/src/daemon/heartbeat.ts`); `stale-daemon-sweeper` |
| Workspace-por-host | `tables/task-workspace-setup-for-host.ts`, `workspace-locations-for-user-for-host.ts`, `repository-locations-for-user-for-host.ts` | estado de preparación de worktrees por host | setup_status/error (`effect-schemas/workspace-setup-*.ts`) |
| ACL de task | `tables/task-user-acl.ts`, `task-organization-acl.ts`, `acl-operations-log.ts` | permission_level read/edit/comment, granted_by | log de operaciones de ACL |
| Usuario / settings | `tables/user-identities.ts`, `user-settings.ts`, `task-user-settings.ts` | preferencias, silencios por task | |
| Context shard | `tables/context-shards.ts` | shard_text, reasoning_text, `evidence_json` (citas a eventos de conversación), released_to_org, dismissed; estados enabled/disabled/dismissed (`contracts/.../context-shards/list.ts`) | "memoria" derivada de conversaciones, revisada y liberable a la organización |
| Slash commands / skills | `tables/agent-slash-commands.ts` | commands[], skills[] por (org, user, host, agente, workspace_path) | descubrimiento por daemon |
| Integraciones | `tables/{github,jira,linear,slack}-integrations.ts`, `slack-notification-automations.ts`, `slack-notification-threads.ts` | automatización: channel, event_types[], owner_user_ids[], enabled | notificaciones externas |
| Session usage events | `tables/session-usage-events.ts` | uso por sesión | alimenta `contracts/.../api/metrics/*` (costo por modelo, por etapa, fan-out por task…) |

Otros conceptos sin tabla propia: **Notification** (derivada, `apps/riptide-ui/src/lib/notifications/notification-row.ts`: kinds approval, ready_for_input, session_failed, workspace_setup_failed, prompt_invite, artifact_comment, thread_reply, diff_comment; con actores y destino); **Next step** (extracción por IA del siguiente paso sugerido, `zodschemas/next-step.ts`, guardado en `sessions.next_step_suggestions`); **Session summary** (`zodschemas/session-summary.ts`); **Workflow/Fase** (la fase es una etiqueta `rpi:*` en la sesión, `packages/ui/src/components/session-label-badge`, y el kanban la mapea a columnas en `apps/riptide-ui/src/lib/kanban/columnEngine.ts`).

No existen como entidad propia: "plan" (es un artefacto Markdown `NN-<tipo>-<slug>.md`, `apps/docs/reference/skills-workflows.md`), "review" (la revisión son los comentarios con `kind` + resolución; no hay recibo ni veredicto global del documento. Los comentarios `approval`/`deletion` son veredictos por bloque), "thread" (es la raíz + respuestas por `reply_to_comment_id`, sin tabla), "team" como grupo de trabajo con permisos finos (existe `teams.ts` pero casi sin campos).

### 1.2 Datos clave del modelo que importan

1. **Task > Session > Event**: el task es el contenedor de largo plazo; la sesión es una conversación con un agente; el estado del task se deriva (`apps/docs/explanation/tasks.md`: "Una sesión es una conversación... un task puede tener varias"). La fase pertenece a la sesión (label), no al task.
2. **Artefacto = archivo con frontmatter en la carpeta del task**, versionado por contenido, con hilos anclados por bloque. El orden/"numeración" `NN-` y las convenciones `create-*`/`iterate-*` están en `apps/docs/reference/skills-workflows.md`.
3. **Comentarios tipados**: `comment | deletion | approval` (`artifact-comment-kind.ts`), con acciones de teclado `d` y `a` (`packages/ui/src/artifact-viewer-v2/toolbar/review-actions.ts`) y cuerpo canónico ("Delete this", "Looks good"). El verdicto sale del `kind`, no del texto.
4. **Entrega de comentarios al agente** como unidad explícita: `ArtifactDeliveryCapability = send | queue | copy`, modo `send | send-and-resolve`, resultado `delivered | delivered-and-resolved | delivered-resolution-failed | failed | copied` (`packages/ui/src/artifact-viewer-v2/delivery/types.ts`); el texto sale como `<comments for="file"><comment id=...>` con contexto del bloque (`artifact-viewer-v2/export/export-feedback.ts`, `packages/session-sdk-tools/src/tools.ts`). El agente tiene herramientas para leer, responder y resolver comentarios (`tools.ts`: get/update/reply para artefactos y para diff).
5. **Comando como cambio de fila**: la web nunca llama al host; escribe la fila de sesión (`prompt` + status `resuming`, o `interrupt_requested`) y el host reacciona (`packages/session-sdk-sessions/src/commands.ts`). Con claims en disco para que un solo proceso actúe (`claims.ts`).
6. **Ancla con huella de contenido, no con offsets**: bloque + vecinos + tipo; reanclaje en dos pasadas y estado `outdated` explícito (`anchor/resolve.ts`).

### 1.3 Su entidad -> la nuestra

| Suya | Nuestra | Equivalencia |
|---|---|---|
| Task | TaskDoc | Equivalente en rol, distinta en contenido: la suya es contenedor sin goal/scope/done_when; la nuestra es contrato autocontenido con compuertas |
| Task.workflow_type + auto_advance_* | RitualDoc/StepDoc, `task_type`, `current_node` | Parcial: ellos eligen entre 5 flujos fijos y flags de avance automático; nosotros tenemos ciclo con compuertas y evidencia (más rico). Lo que nos falta es **avance automático configurable por transición** |
| Session | RunDoc | Parcial: RunDoc es un intento supervisado con run_dir, outcome, commit; la sesión suya añade estado vivo (13 estados), contexto/costo, fork/handoff. No tenemos estado vivo ni costo |
| Session.status (13 estados) | RunDoc.outcome (in_progress/success/failure/aborted) | Parcial |
| Session fork / handoff | (nada) | No existe |
| Approval (permiso de herramienta) | (nada; lo más cercano: ReviewDoc `owner`) | No existe |
| Conversation event | (transcript en `session_path` del RunDoc) | Parcial: guardamos ruta y hash del transcript, no eventos |
| Queued message | InboxNoteDoc | Parcial: nuestros mensajes son entre repos, no hacia un agente vivo |
| Artifact | cualquier doc del store (TaskDoc, AtomDoc, plan del cajón) | Equivalente: todo documento sldb ya es "artefacto con frontmatter". Sin versiones nombradas ni compartir |
| Artifact version | historial git + `input_sha256` de ReviewDoc | Parcial: tenemos git y hashes, no una lista de versiones navegable en la UI |
| Artifact comment | CommentDoc | Parcial: tenemos ancla por cita + campo (`Anchor {quote, field}` en `ui/src/screens/Comentarios.tsx`), resolver; faltan respuestas (hilo), kind, reanclaje, outdated, comentarios del agente |
| Diff comment | (nada) | No existe |
| Comment.kind approval/deletion | ReviewDoc.verdict (accepted/rejected) | Parcial: veredicto global del documento vs por bloque |
| Commit ledger (atribución confirmed/inferred/human) | trailer del closeout commit + RunDoc.commit_sha/session_sha256 | Parcial: atamos commit de cierre a run; no registramos todos los commits ni atribución |
| Pull request + review_decision | (PR es externo; `desk/` lo menciona en cierre) | No existe |
| Host / daemon | registro de repos + herdr/scion/pane en RunDoc | Parcial |
| Organization / team / user / ACL | (ninguno; `owner`, `actor`, `disposed_by` son strings) | No existe y no hace falta (uso personal) |
| Project / Workspace | RepositoryDoc / registro de repos/desks | Equivalente |
| Context shard (memoria con evidencia) | PillDoc / AtomDoc / ProtoAtomDoc | Parcial: nuestros átomos son memoria curada a mano; no extraemos candidatos de conversaciones ni citamos el evento de origen |
| Next step suggestion | `current_node` + siguiente transición del ciclo | Parcial: nosotros calculamos el siguiente paso por regla; ellos lo extraen de la salida del agente |
| Notification / inbox de atención | InboxNoteDoc + pantalla Inbox | Parcial: la suya es una vista derivada de eventos (aprobación, comentario, fallo), no solo mensajes |
| Task labels de fase + Kanban | BoardDoc + pantalla Board/Fases | Equivalente |
| Slack/GitHub/Linear/Jira integraciones | (ninguna) | No existe |
| Métricas (costo, sesiones, tokens) | (ninguna) | No existe |

### 1.4 Conceptos suyos que valdría la pena modelar

1. **Hilo de comentarios con tipo y respuestas** (comment/deletion/approval + `reply_to` + resuelto en la raíz). Porque CommentDoc hoy es plano; los hilos permiten revisión humano-agente de ida y vuelta. Costo bajo, valor alto. Fuente: `tables/artifact-comments.ts`, `zodschemas/artifact-comment-kind.ts`.
2. **Estado "outdated" de un ancla**, con huella de contenido (bloque + vecinos) y versión de creación (`created_at_artifact_version_id`). Porque nuestras tareas se editan (los campos goal/scope cambian) y hoy el ancla por cita se rompe en silencio. Fuente: `anchor/resolve.ts`, `anchor/types.ts`.
3. **Entrega explícita de comentarios al agente** (send / queue / copy, con o sin resolver, y resultado tipado). Porque cierra el lazo revisión -> agente; hoy el comentario no llega solo al agente que ejecuta la tarea. Fuente: `artifact-viewer-v2/delivery/types.ts`.
4. **Comentario creado por agente** (`created_by_agent`) y herramientas del agente para leer/responder/resolver comentarios. Porque el agente debe poder contestar el hilo. Fuente: `session-sdk-tools/src/tools.ts`.
5. **Estado vivo de la corrida** (running, needs_approval, ready_for_input, lost/stalled, interrupt_requested...) con actividad reciente y el "task status agregado" (`aggregateTaskStatus`). Porque la pantalla Agentes mostraría qué pide atención sin abrir cada run. Fuente: `session-status.ts`, `sidebar/types.ts`.
6. **Aprobaciones como entidad** con sugerencias aplicables (approve/deny + "aplicar estas reglas de permiso"). Aplica si despachamos agentes con permisos interactivos; hoy usamos ReviewDoc `owner` solo para decisiones de ADR. Fuente: `tables/approvals.ts`. Prioridad media.
7. **Fork y handoff de corrida** (`forked_from_session_id`, `handoff_source_session_id`; skill `teleport` que escribe un `handoff.md` y empuja la rama: `apps/riptide-humanlayer-claude-plugin/skills/teleport/SKILL.md`). Porque nuestros RunDoc `-a2` ya son reintentos, pero no hay relación explícita entre intentos ni documento de traspaso.
8. **Avance automático por transición** (`auto_advance_*`). Porque deskops avanza a mano; permitir "al cerrar la investigación pasa a diseño sin pedir confirmación" por task.
9. **Next step como tarjeta**: al terminar una fase la UI ofrece un botón con el siguiente paso preparado (`apps/riptide-ui/src/minimalist/components/NextStepCard.tsx`). Nuestro ciclo ya sabe el siguiente nodo; falta la afordancia.
10. **Ledger de commits con atribución** (confirmed/inferred/human) por tarea. Porque habilita "qué commits pertenecen a esta tarea" sin depender del commit de cierre. Fuente: `tables/commits.ts`. Prioridad baja-media.
11. **Marca de "revisado" por archivo/línea y progreso** (`review-progress.tsx`, `taskDiffReviewMarksStore`). Aplica a la revisión de la tarea: marcar campos (goal, scope, validation...) como revisados. Prioridad baja.
12. **Evidencia citada en memoria extraída** (context shards con `evidence_json`). Idea para proponer átomos candidatos desde runs con cita al evento. Prioridad baja; requiere un modelo.
13. **Archivo/tombstone y soft delete** (`is_deleted`, `archived`) y "papelera" (`.trash`, `session-sdk-artifacts/src/rules.ts`). Menor.

Conceptos suyos que NO conviene traer: organización/teams/ACL/billing (`tables/organizations.ts`, `packages/billing`), multiplayer prompting (`tables/sessions.ts`), enlaces públicos y comentaristas anónimos, integraciones Slack/Jira/Linear/GitHub, Electric/Postgres, trabajo de hosts remotos y actualizaciones de daemon, métricas por usuario.

---

## 2. Features (independientes de Claude Code)

Estado en deskops: S = ya lo tiene, M = a medias, N = no. Esfuerzo para traerlo sobre sldb: S (<1 día), M (2-4 días), L (más de una semana).

| # | Feature de humanlayer | Dónde | deskops | Esfuerzo |
|---|---|---|---|---|
| 1 | Tasks con sesiones múltiples y artefactos compartidos | `apps/docs/explanation/tasks.md`, `tables/tasks.ts` | M (TaskDoc + RunDocs; sin lista de artefactos por tarea) | S |
| 2 | Flujos por fases (RPI, PRD-TDD, oneshot, freeform) con artefactos por fase y reglas `create-*`/`iterate-*` | `apps/docs/reference/skills-workflows.md`, `explanation/workflow-phases.md` | S (RitualDoc, task_type, ciclo con compuertas) | n/a |
| 3 | Avance automático entre fases (banderas por transición) | `tables/tasks.ts` (`auto_advance_*`) | N | S-M |
| 4 | Siguiente paso sugerido con botón de un clic | `NextStepCard.tsx`, `zodschemas/next-step.ts` | M (el ciclo sabe el nodo siguiente; la UI no ofrece el botón) | S |
| 5 | Visor de artefacto Markdown con comentarios por bloque/selección, rail de comentarios, gutter, outline | `packages/ui/src/artifact-viewer-v2/*` | M (Comentarios.tsx por cita) | M-L |
| 6 | Hilos de comentarios con respuestas, resolver, soft delete | `tables/artifact-comments.ts`, `comments/ArtifactCommentThread.tsx` | M (resolver sí; respuestas no) | S-M |
| 7 | Comentarios tipados (Delete / Approve) con atajos `d`/`a` | `toolbar/review-actions.ts` | N | S |
| 8 | Reanclaje de comentarios y estado Outdated | `anchor/resolve.ts`, `anchor/doc-text-search.ts` | N | M |
| 9 | Versiones de artefacto con selector y diff entre versiones (+/- líneas) | `ArtifactVersionSelectors.tsx`, `useArtifactVersions.ts`, `artifact-viewer-v2/diff/ArtifactVersionDiff.tsx` | M (git; sin selector en UI) | M |
| 10 | Entregar comentarios al agente (send/queue/copy, resolver al enviar) y exportar a Markdown | `delivery/*`, `export/export-feedback.ts` | N | M |
| 11 | El agente lee/responde/resuelve comentarios | `session-sdk-tools/src/tools.ts` | N (CLI deskops podría exponerlo) | S-M |
| 12 | Revisión de diff con comentarios por línea, árbol de archivos, progreso revisado, comparación de versiones | `packages/ui/src/components/diff-review/*`, `apps/riptide-ui/src/components/diffs/*` | N | L |
| 13 | Estados de sesión en vivo y estado agregado por task | `session-status.ts`, `lib/taskStatus` | M (RunDoc.outcome) | M |
| 14 | Aprobaciones de herramientas interactivas con sugerencias de permiso | `tables/approvals.ts`, `AskCard.tsx` | N | M |
| 15 | Cola de mensajes a una sesión ocupada y mensaje al interrumpir | `tables/queued-messages.ts`, `QueuedMessagesPane.tsx` | N | M |
| 16 | Interrumpir / reanudar / fork / handoff de sesión | `contracts/.../api/sessions/{interrupt,continue,fork,handoff}.ts`, `session-sdk-sessions/src/commands.ts` | N | M-L |
| 17 | Teleport: mover la tarea a otro host con `handoff.md` | `skills/teleport/SKILL.md` | N | M |
| 18 | Inbox de atención (notificaciones derivadas: aprobación, listo, fallo, comentario, respuesta) con teclas j/k/e | `lib/notifications/notification-row.ts`, `minimalist/components/AttentionList.tsx` | M (Inbox de notas entre repos) | M |
| 19 | Kanban por fase con tarjetas (estado, sin leer, nº de comentarios, avatares) | `packages/ui/src/components/kanban/*`, `lib/kanban/columnEngine.ts` | S (pantallas Board/Fases) | S para tarjetas más ricas |
| 20 | Grafo de flujo de fases (nodos de fase + aristas de artefacto/auto-avance) | `packages/ui/src/components/workflow-graph/*` | S (pantalla Flujo, BPMN por specIR) | n/a |
| 21 | Ledger de commits con atribución a sesión/task | `tables/commits.ts` | M (commit de cierre por tarea) | M |
| 22 | PR vinculado a sesiones con estado de revisión | `tables/pull-requests.ts`, `PullRequestPanel.tsx` | N | M |
| 23 | Automatización headless (`humanlayer automation run`) con token personal | `apps/docs/guide/automation-sessions.md`, `contracts/.../automation/run-prepare.ts` | M (`deskops` despacha agentes por herdr/scion) | n/a |
| 24 | Barra de comandos (⌘K), catálogo central de atajos, ayuda `?`, secuencias `g t` | `apps/riptide-ui/src/hotkeysCatalog.ts`, `components/CommandPalette.tsx`, `hotkey-help-modal.tsx` | N (no verificado en `ui/src`; no vi paleta) | M |
| 25 | Memoria derivada con evidencia (context shards) | `tables/context-shards.ts`, `routes/_app/context-shards` | N | L |
| 26 | Métricas de uso/costo | `contracts/.../api/metrics/*` | N | L (poco valor para uso personal) |
| 27 | Compartir por enlace y permisos (view/comment) | `tables/artifacts.ts`, `contracts/.../api/sharing` | N | no aplica |
| 28 | Workspaces/worktrees preparados por host | `docs/guide/workspaces.md`, `tables/task-workspace-setup-for-host.ts` | N (las tareas de deskops no lo modelan) | M |
| 29 | Integraciones Slack/GitHub/Linear/Jira | `tables/*-integrations.ts` | N | no aplica |
| 30 | Sync en tiempo real (Electric) y modo offline | `apps/riptide-electric-proxy`, `SyncOfflineBanner.tsx` | N | no aplica; sldb tiene su propio mecanismo |

---

## 3. UI

### 3.1 Pantallas (rutas en `apps/riptide-ui/src/routes`)

- `_app/index.tsx`, `_app/board.tsx`, `sessions/index.tsx`, `sessions/$sessionId.tsx`, `sessions/draft.tsx`, `tasks/$taskId.tsx`, `tasks/new.tsx`, `_app/artifacts.tsx`, `_app/pull-requests.tsx`, `_app/context-shards`, `archive/{tasks,sessions}.tsx`, `shared/artifacts/$artifactId.tsx`, `hosts.tsx`, `settings/*` (general, agent, git, keybindings, daemons, billing, users, access-requests, diagnostics, projects...).
- Dos interfaces sobre los mismos datos: estándar y "minimalist" (`apps/riptide-ui/src/minimalist/AGENTS.md`: "comparte datos, bifurca la UI"). La minimalista es la más reciente y la más cercana a lo que queremos: `AttentionList`, `BoardPage`, `DocThread`, `ReviewPanel`, `NextStepCard`, `AskCard`, `Composer`, `ArtifactPanel`, `PullRequestPanel`, `SearchPalette` (en `minimalist/components/`).
- Admin web (`apps/riptide-cloud/src/components`): `TasksListPage`, `TaskArtifactViewer`, `artifact-viewer-v2` (copia del visor, con el paquete `packages/ui`), tabla de tasks/artefactos, métricas, org, invitaciones, solicitudes de acceso.

### 3.2 Componentes y patrones notables

| Patrón | Dónde | Qué hace |
|---|---|---|
| Visor de artefacto con rail de comentarios | `packages/ui/src/artifact-viewer-v2/layout/ArtifactViewerWorkspace.tsx`, `comments/ArtifactReviewRail.tsx`, `ArtifactCommentRailComposition.tsx` | Documento a la izquierda, rail de hilos a la derecha, filtros Open/Resolved/All (`comment-visibility.ts`) |
| Superposiciones sobre el documento | `overlay/CommentGutterOverlayV2.tsx`, `CommentRangeRailOverlayV2.tsx`, `CommentApproximateMarkerOverlayV2.tsx` | marca en el margen, barra de rango, marcador aproximado para Outdated |
| Resaltado y foco con ProseMirror/TipTap | `viewer/CommentHighlightExtension.ts`, `KeyboardFocusExtension.ts`, `SectionFoldingExtension.ts` (`folding/`) | decoraciones del comentario, foco por teclado, plegado por sección |
| Barra flotante de selección | `toolbar/SelectionToolbar.tsx`, `comments/ArtifactSelectionToolbar.tsx`, `review-actions.ts` | Comment / Delete / Approve al seleccionar |
| Compositor de comentarios y respuesta | `compose/BlockCommentComposer.tsx`, `ReplyComposer.tsx`, `ArtifactCommentEditForm.tsx`, `compose/comment-doc.ts` | editor de texto enriquecido; borradores persistentes (`useDraftField`) |
| Hilo | `comments/ArtifactCommentThread.tsx`, `ArtifactCommentReply.tsx`, `ArtifactCommentActionsMenu.tsx`, `CommentOriginalText.tsx`, `UnverifiedIdentityBadge.tsx`, `thread-dismissal.ts` | raíz + respuestas, acciones, texto original citado |
| Esquema (outline) del documento con conteo de comentarios | `toc/ArtifactOutline.tsx`, `build-outline.ts`, `comment-counts.ts`, `active-outline-section.ts` | tabla de contenido con sección activa |
| Selector de versión y diff entre versiones | `apps/riptide-ui/src/components/artifact-viewer-v2/ArtifactVersionSelectors.tsx`, `useArtifactVersions.ts`, `packages/ui/src/artifact-viewer-v2/diff/ArtifactVersionDiff.tsx` | origen/destino, `V3 Actual`, +N -M líneas y fecha |
| Vista cruda | `viewer/RawArtifactView.tsx` | alterna con el renderizado |
| Entrega al agente | `delivery/BulkDeliveryControl.tsx`, `ThreadDeliveryControl.tsx`, `apps/riptide-ui/src/components/SendCommentsSplitButton.tsx`, `comment-delivery/*` | botón dividido "Enviar / Enviar y resolver / Copiar", por hilo y en lote; paleta de comandos y atajos (`useCommentSendCommandPaletteActionsAndHotkeys.ts`) |
| Enlaces profundos a un comentario | `comments/comment-deep-link.ts`, `useCommentDeepLink.tsx`, `DeepLinkHandler.tsx` | URL a un hilo |
| Revisión de diff | `packages/ui/src/components/diff-review/*` (árbol `DiffFileTree.tsx`, `review-scope-control.tsx`, `diff-comparison-control.tsx`, `review-progress.tsx`, `reset-review-dialog.tsx`, `DiffHotkeyFooter.tsx`), renderizado con `@pierre/diffs` (`PierreCodeFence.tsx`, `minimalist/components/ReviewPanel.tsx`) | comentarios por rango de líneas, progreso revisado, comparar contra versión anterior |
| Kanban | `packages/ui/src/components/kanban/KanbanBoard.tsx`, `types.ts`; `minimalist/components/BoardPage.tsx` (columnas por fase, alcance "Mine/Everyone") | tarjeta con estado, sin leer, nº de comentarios y comentaristas |
| Grafo de fases | `packages/ui/src/components/workflow-graph/*` (`phase-node.tsx`, `artifact-edge.tsx`, `auto-advance-edge.tsx`, `layout.ts`) | nodos de fase con aristas por artefacto y por avance automático (ver `docs/explanation/workflow-phases.md`) |
| Estados de sesión | `minimalist/lib/status.ts` (`LABELS`, `statusAnnouncement` para lectores de pantalla), `components/OperationStatusRow.tsx`, `session-label-badge.tsx`, `loading-status-bar.tsx`, `omni-spinner.tsx` | etiquetas de estado fijas: Queued, Preparing workspace, Starting, Running, Idle, Needs approval, Waiting for usage limit, Interrupting, Interrupted, Failed, Stalled |
| Inbox de atención | `minimalist/components/AttentionList.tsx` (j/k/↑/↓ para moverse, `e` para descartar; foco se desplaza a la fila vecina) | notificaciones agrupadas por actor y contador |
| Atajos | `apps/riptide-ui/src/hotkeysCatalog.ts` (catálogo único con `reactHotkeys` + `display` por plataforma; secuencias `g>t`), `HotkeyScopeBoundary.tsx`, `KeyboardAreaArbiter.tsx`, `keyboard-area-arbitration.ts`, `keyboard-focus-transfer.ts`, `artifact-viewer-v2/keyboard-ownership.ts`, `packages/ui/.../hotkey-help-modal.tsx` | alcance por área, arbitraje de quién posee el teclado, ayuda con `?` |
| Paleta de comandos | `components/CommandPalette.tsx`, `minimalist/components/SearchPalette.tsx`, `PaletteItems.tsx` | ⌘K |
| Mermaid en Markdown | `packages/ui/src/components/mermaid-diagram.tsx`, `mermaid-fullscreen.stories.tsx` | |
| Tarjetas de aprobación | `minimalist/components/AskCard.tsx` | herramienta, entrada colapsable, aprobar/denegar, sugerencias |
| Sidebar de tareas con sesiones | `packages/ui/src/components/sidebar/*`, `components/sidebar-task-tree/*` | árbol task > sesión, estado agregado, sin leer |
| Estado de sync / offline | `SyncOfflineBanner.tsx`, `NetworkOfflineBanner.tsx`, `HostOfflineBadge.tsx` | banners |
| Storybook | `packages/ui/storybook`, `*.stories.tsx` en casi todo | documentación y pruebas visuales de componentes |

Observación: los componentes de `packages/ui` están construidos sobre **shadcn/ui + Tailwind + Radix** (`packages/ui/components.json`, `src/components/{button,dialog,select,...}.tsx`). Nuestra UI usa **Astryx** (`@astryxdesign/core/*` en `ui/src/screens/Comentarios.tsx`). Cualquier componente que se copie hay que **reescribirlo sobre Astryx**; la lógica pura (sin JSX) sí es reutilizable tal cual.

### 3.3 Qué copiar a Astryx, priorizado

1. **Hilo de comentarios con respuestas, resolver y kind (Delete/Approve)** sobre `Comentarios.tsx`. Lógica reutilizable tal cual: `comments/resolution.ts` (partición abiertos/resueltos por raíz), `comments/project-comments.ts`, `comments/comment-visibility.ts`, `toolbar/review-actions.ts`. UI: rehacer en Astryx (Card + VStack + Badge), no copiar JSX.
2. **Anclaje robusto + estado Outdated.** Reutilizable casi tal cual en la parte pura: `anchor/types.ts`, `anchor/resolve.ts`, `anchor/doc-text-search.ts` (normalización, candidatos por bloque, puntuación con vecinos). Dependen de posiciones ProseMirror (`block-text-offsets.ts`): hay que adaptarlas a nuestro render de campos de tarea (texto plano por campo), así que se reescribe la capa de posiciones y se conserva el algoritmo de huella (bloque + vecinos + tipo + paso exacto/normalizado/outdated).
3. **Barra de acciones de entrega al agente** (Enviar / Enviar y resolver / Copiar). Copiar `delivery/types.ts` y `export/export-feedback.ts` (formato `<comments for=...>`) como contrato; el control (`BulkDeliveryControl.tsx`, `SendCommentsSplitButton.tsx`) se rehace con Astryx.
4. **Selector de versión + diff entre versiones** (`ArtifactVersionSelectors.tsx`, `useArtifactVersions.ts`, `ArtifactVersionDiff.tsx`). Rehacer: la fuente de versiones sería el historial git del documento de la tarea (o el hash que ya guardamos en ReviewDoc), no una tabla.
5. **Tarjetas de Board más ricas** (nº de comentarios abiertos, estado vivo del run, sin leer): `kanban/types.ts` como modelo de datos. Rehacer UI.
6. **Estados de corrida con etiqueta fija y anuncio accesible** (`minimalist/lib/status.ts`): copiar el mapa de estados y los textos, ajustados a nuestros nodos (ejecución/pruebas/cierre) y a RunDoc.outcome.
7. **Catálogo único de atajos y ayuda `?`** (`hotkeysCatalog.ts`, `hotkey-help-modal.tsx`, `HotkeyScopeBoundary.tsx`, `keyboard-area-arbitration.ts`): copiar el patrón de datos (definiciones con `display` por plataforma, secuencias `g t`); la arbitración depende de `react-hotkeys-hook` (`reactHotkeys`), no verificado que ya lo usemos.
8. **Inbox de atención derivado** (`notification-row.ts` + `AttentionList.tsx` con j/k/e): la fila derivada y el manejo de foco son reutilizables; hay que decidir qué eventos de deskops alimentan la lista (comentario abierto en una tarea, recibo pendiente, run fallido, nota entrante).
9. **Tarjeta "Siguiente paso"** (`NextStepCard.tsx`): rehacer; es una afordancia sobre el nodo siguiente del ciclo.
10. **Revisión de diff** (`diff-review/*`): no copiar ahora. Requiere el renderizador `@pierre/diffs` (dependencia externa; no verificado su licencia) y un modelo de comentarios de diff. Solo vale si la UI llega a revisar código del PR.
11. **Outline con conteo de comentarios** (`toc/*`): útil para tareas largas; baja prioridad.
12. **Storybook por componente**: patrón de trabajo, no código.

### 3.4 Qué se puede reutilizar tal cual y qué rehacer

Licencia: Apache 2.0 (`LICENSE`); `NOTICE` lista carpetas vendorizadas con MIT que NO son relevantes (`vendor/effect-orpc`, `packages/y-durable-streams`, `tools/oxlint/anti-slop`). Reutilizar código exige conservar el aviso de copyright y la licencia, y marcar los archivos modificados (Apache 2.0, sección 4). Sugerencia: un `NOTICE` en el repo de deskops que cite `humanlayer/humanlayer`, y un comentario de cabecera en cada archivo derivado.

**Reutilizables casi tal cual (TypeScript sin JSX ni dependencia de shadcn):**
- `packages/db/src/zodschemas/artifact-comment-kind.ts`, `artifact-comment-anchor.ts`, `diff-comment-anchor.ts` (esquemas; los nuestros serían modelos sldb, pero el contenido sirve de plantilla).
- `packages/ui/src/artifact-viewer-v2/comments/resolution.ts`, `project-comments.ts`, `comment-visibility.ts`, `thread-dismissal.ts`.
- `anchor/resolve.ts`, `anchor/doc-text-search.ts`, `anchor/types.ts` (con la salvedad de posiciones).
- `delivery/types.ts`, `export/export-feedback.ts`, `lib/comment-utils` (la función `formatAllThreadsForLlm`, no leí su archivo; ruta `packages/ui/src/lib/comment-utils`, no verificada).
- `toolbar/review-actions.ts`.
- `apps/riptide-ui/src/hotkeysCatalog.ts` (la parte de datos y `formatShortcut`).
- `session-sdk-artifacts/src/frontmatter.ts`: parser de frontmatter YAML simple (no lo necesitamos: sldb ya parsea).
- `session-sdk-sessions/src/commands.ts`: regla "cambio de fila -> comando" (idea; nosotros no tenemos sync por filas).
- `session-sdk-sessions/src/claims.ts`: reclamo con archivo `wx` para que un solo proceso actúe (útil si varias sesiones de agentes procesan el mismo mensaje; ya lo tenemos en espíritu con herdr, no verificado).

**Conviene rehacer (dependen de shadcn/Tailwind/Radix/TipTap/Electric/React Query/TanStack DB):** todo `*.tsx` de `packages/ui/src/components`, `artifact-viewer-v2/viewer/*` (TipTap/ProseMirror), `overlay/*`, `folding/*`, `diff-review/*` (Pierre), `workflow-graph/*` (React Flow, no verificado en el código leído pero el layout está en `layout.ts`), las pantallas de `apps/riptide-ui` y `minimalist` (acopladas a `useSync`, oRPC y Electric).

---

## 4. Los 5 cambios de más valor para deskops (en orden)

1. **Hilos de comentarios completos en CommentDoc**: respuestas (`reply_to`), `kind` (comment/deletion/approval), resolución en la raíz, `created_by_agent`, autor. Es el cambio más barato (S-M) y desbloquea los siguientes; base: `tables/artifact-comments.ts`, `zodschemas/artifact-comment-kind.ts`, `comments/resolution.ts`. Regla sldb: el estado del hilo es el del documento raíz; las respuestas lo siguen.
2. **Ancla con huella + estado `outdated`** en CommentDoc (bloque/campo + texto vecino + versión de la tarea al crear el comentario). Hoy `Anchor {quote, field}` se rompe en silencio al editar la tarea. Algoritmo de `anchor/resolve.ts`; implementable como regla/consulta sldb sobre el texto actual del campo.
3. **Entrega de comentarios al agente y herramientas del agente sobre comentarios**: un comando (`deskops comment send --task X [--resolve]`, `comment reply`, `comment resolve`) que exporta los hilos abiertos con el formato `<comments for=...>` (`export-feedback.ts`) y registra el resultado de la entrega. Cierra el lazo revisión -> agente -> respuesta. Debe ser parte del CLI deskops existente, no un wrapper.
4. **Estado vivo de la corrida y atención** en las pantallas Agentes/Board/Inbox: mapa de estados con etiqueta fija (`minimalist/lib/status.ts`), estado agregado por tarea (`aggregateTaskStatus`) y una lista de atención derivada (`notification-row.ts`, `AttentionList.tsx`) con teclado j/k/e. Fuente de datos: RunDoc.outcome ampliado (running, needs_input, stalled) + comentarios abiertos + recibos pendientes.
5. **Selector de versión con diff entre versiones del documento de la tarea** y **avance automático por transición** (flags tipo `auto_advance_*`) con tarjeta "Siguiente paso". Es el cambio de mayor esfuerzo (M) pero el que acerca deskops a la experiencia de revisión de planes; la versión sale del historial git y de los hashes de ReviewDoc.

Fuera de la lista a propósito: revisión de diff de código (L, depende de librería externa y de un modelo de diff), aprobaciones de herramientas (solo si despachamos agentes interactivos), memoria derivada de conversaciones (L), métricas, compartir, organizaciones. Ninguna es necesaria para el uso actual.
