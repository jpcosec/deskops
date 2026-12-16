// Lógica pura de las escrituras hacia las operaciones de deskops2 y del dibujo de
// recibos/títulos. Sin React ni DOM, para probarla con vitest en node.
// Contratos (deskops2/surfaces/http.py, un POST por operación, cuerpo = sus argumentos):
// POST /api/advance/task {task, version} (version = revision/ETag de la vista task),
// POST /api/message/ack y /api/promote/inbox-to-drawer-task {selector, version}
// (version = sha256 de los bytes de la nota); si la operación rechaza responden
// {ok:false, error:{code, type, message}} (409 si la versión quedó vieja).
import type {TaskComment, Agents, Board, Card, DrawerItem, Gate, Note, Receipt, TaskDetail, UiConfig} from './api';

export type GateLike = Pick<Gate, 'relation_type' | 'target' | 'holds'> & {condition?: string};
export type AdvanceTask = {id: string; gates: GateLike[]; on_board?: boolean};

/** El primer gate que se cumple hoy, o null (el destino del botón Avanzar). */
export function holdingGate(task: AdvanceTask): GateLike | null {
  return task.gates.find(gate => gate.holds) ?? null;
}

/** Por qué no se puede avanzar, o null si el botón debe habilitarse. */
export function advanceBlockReason(task: AdvanceTask): string | null {
  if (task.on_board === false) return 'La tarea no está en el Board; no se avanza desde aquí.';
  if (!task.gates.length) return 'No hay transición que salga de este nodo.';
  if (!holdingGate(task)) {
    return `Ningún gate se cumple: ${task.gates.map(gate => gate.condition || gate.relation_type).join('; ')}`;
  }
  return null;
}

/** Cuerpo de POST /api/advance/task: los argumentos de `advance_task` (version = ETag de la vista). */
export function advanceBody(id: string, revision: string): {task: string; version: string} {
  return {task: id, version: revision};
}

/** Cuerpo de POST /api/message/ack y /api/promote/inbox-to-drawer-task (version = sha256 de la nota). */
export function inboxBody(note: string, revision: string): {selector: string; version: string} {
  return {selector: note, version: revision};
}

/** Ruta POST de cada acción del Inbox: la operación de deskops2 que la hace. */
export const INBOX_PATHS = {ack: '/api/message/ack', promote: '/api/promote/inbox-to-drawer-task'} as const;
export const ADVANCE_PATH = '/api/advance/task';

/** Una nota se puede reconocer si no está reconocida y trae su revision (la guarda). */
export function canAck(note: Note): boolean {
  return !note.acknowledged && Boolean(note.revision);
}

export function canPromote(note: Note): boolean {
  return Boolean(note.revision);
}

/** El mensaje de error de deskops2 tal cual lo sirve el sobre HTTP, con el prefijo por estado. */
export function formatActionError(status: number, body: unknown): string {
  const error = (body as {error?: unknown} | null)?.error;
  const message = typeof error === 'string'
    ? error
    : (error as {message?: unknown} | null)?.message;
  const text = typeof message === 'string' && message ? message : `HTTP ${status}`;
  return status === 409 ? `Conflicto: ${text}` : `Error: ${text}`;
}

/** La línea de recibo del contrato: `receipt <id> <kind> <verdict> <anchor_state> <created_at>`. */
export function receiptLine(receipt: Receipt): string {
  return `receipt ${receipt.id} ${receipt.kind} ${receipt.verdict} ${receipt.anchor_state} ${receipt.created_at}`;
}

/** El commit de una corrida como lo muestra Agentes: 12 caracteres o '—' sin commit. */
export function shortCommit(commit?: string | null): string {
  return commit ? commit.slice(0, 12) : '—';
}

/** `?desk=<id>` para GET/POST de la superficie HTTP ('' si es el desk por defecto del servidor). */
export function deskQuery(desk?: string | null): string {
  return desk ? `?desk=${encodeURIComponent(desk)}` : '';
}

/** Ruta (tras `/api/`) de la operación `view`: `view?vista=<vista>` con desk, tarea (`task`) y refresco manual (`_r`). */
export function viewSuffix(view: string, opts: {desk?: string | null; id?: string; refresh?: number} = {}): string {
  const search = new URLSearchParams({vista: view});
  if (opts.desk) search.set('desk', opts.desk);
  if (opts.id) search.set('task', opts.id);
  if (opts.refresh) search.set('_r', String(opts.refresh));
  return `view?${search.toString()}`;
}

/** Ruta de un POST de escritura con el desk activo (`?desk=`), como hacía el shell vanilla. */
export function postPath(path: string, desk?: string | null): string {
  return `${path}${deskQuery(desk)}`;
}

function externalBase(url?: string | null): string {
  return url ? (url.endsWith('/') ? url : `${url}/`) : '';
}

/** Enlace a Inspect (`<base>?id=TaskDoc:<id>`; sin id, la base tal cual), como el vanilla. */
export function inspectHref(config: UiConfig | null | undefined, id?: string | null): string {
  const base = externalBase(config?.inspect_url);
  return id ? `${base}?id=${encodeURIComponent(`TaskDoc:${id}`)}` : base;
}

/** Enlace a Workbench (`<base>#/workbench?doc=TaskDoc:<id>&lens=fierros`), como el vanilla. */
export function workbenchHref(config: UiConfig | null | undefined, id: string): string {
  return `${externalBase(config?.workbench_url)}#/workbench?doc=${encodeURIComponent(`TaskDoc:${id}`)}&lens=fierros`;
}

/** Los 12 primeros caracteres de una revisión, como muestran los diálogos del vanilla. */
export function shortRevision(revision: string): string {
  return revision.slice(0, 12);
}

/** Cuerpo del diálogo de confirmación de Avanzar (espejo del texto del shell vanilla). */
export function advanceConfirmBody(task: {id: string; current_node: string; gates: GateLike[]}, revision: string): string {
  const gate = task.gates.find(g => g.holds);
  return `Se avanzará ${task.id} de ${task.current_node} a ${gate ? gate.target : '—'} con deskops (guarda de revisión ${shortRevision(revision)}).`;
}

/** Cuerpo del diálogo de confirmación del Inbox (ack/promote), espejo del vanilla. */
export function inboxConfirmBody(action: 'ack' | 'promote', note: Pick<Note, 'id' | 'revision'>): string {
  const guard = shortRevision(note.revision ?? '');
  return action === 'ack'
    ? `Se marcará ${note.id} como reconocida con deskops message ack (guarda ${guard}).`
    : `Se creará una tarea diferida en desk/drawer/tasks desde ${note.id} y la nota saldrá del inbox, como hace deskops promote inbox-to-drawer-task (guarda ${guard}).`;
}

export type InboxFilter = 'all' | 'open' | 'acked';

/** Notas visibles según Abiertas/Todas/Reconocidas, como los filtros del vanilla. */
export function filterNotes(notes: Note[], filter: InboxFilter): Note[] {
  if (filter === 'open') return notes.filter(n => !n.acknowledged);
  if (filter === 'acked') return notes.filter(n => n.acknowledged);
  return notes;
}

/** Ruta completa de una nota: `sender → target`, con `¿?` si falta un extremo. */
export function noteRoute(note: Pick<Note, 'sender' | 'target'>): string {
  return `${note.sender || '¿?'} → ${note.target || '¿?'}`;
}

/** Líneas del frontmatter de la tarea, como las dibujaba el documento del vanilla. */
export function frontmatterLines(task: TaskDetail): string[] {
  const lines = ['---', `id: ${task.id || '—'}`, `status: ${task.status || '—'}`, `current_node: ${task.current_node || '—'}`, `task_type: ${task.task_type || '—'}`];
  if (task.closeout) lines.push(`closeout_evidence: [${task.closeout.declared.join(', ')}]`);
  if (task.from_drawer) lines.push(`from_drawer: ${task.from_drawer}`);
  lines.push(`path: ${task.path || '—'}`, '---');
  return lines;
}

/** Evidencia de cierre que se cumple y total (`[holds, total]`), como en el vanilla. */
export function evidenceCount(task: Pick<Card, 'closeout'>): [number, number] {
  const evidence = task.closeout?.evidence ?? [];
  return [evidence.filter(item => item.state === 'holds').length, evidence.length];
}

const FINDING_LEVEL_LABELS: Record<string, string> = {error: 'error', warning: 'aviso', info: 'info'};

/** Etiqueta visible del nivel de un finding de gate; el desconocido se muestra tal cual. */
export function findingLabel(level?: string): string {
  return (level && FINDING_LEVEL_LABELS[level]) || String(level ?? '');
}

/** El sujeto de un finding es `<Modelo>:<id>` (puede llevar `doc:` y `@sha256:...`); es la tarea si su id coincide. */
export function findingSubjectIsTask(subject: string | undefined, taskId: string): boolean {
  if (!subject) return true;
  return subject.split('@')[0].split(':').pop() === taskId;
}

/** Contadores de la navegación ('' cuando la vista aún no cargó), como los chips del vanilla. */
export function navCounts(parts: {board?: Board | null; drawer?: {count: number} | null; inbox?: {open: number} | null; agents?: Agents | null}): {tasks: string; drawer: string; inbox: string; workers: string} {
  return {
    tasks: parts.board ? String(parts.board.counts.tasks) : '',
    drawer: parts.drawer ? String(parts.drawer.count) : '',
    inbox: parts.inbox ? String(parts.inbox.open) : '',
    workers: parts.agents && parts.agents.live_workers !== null ? String(parts.agents.live_workers) : '',
  };
}

/** Título visible de un elemento del drawer: heading del markdown, o su title, o su id. */
export function drawerTitle(item: DrawerItem): string {
  const heading = item.markdown.split('\n').find(line => line.startsWith('# '));
  if (heading) return heading.slice(2);
  return item.title || item.id;
}

/** Estado humano de una tarea, derivado de status, current_node y gates. */
export type TaskState = 'borrador' | 'ejecucion' | 'pruebas' | 'cierre' | 'cerrada' | 'trabada';
export const TASK_STATES: TaskState[] = ['borrador', 'ejecucion', 'pruebas', 'cierre', 'cerrada', 'trabada'];
export const STATE_LABEL: Record<TaskState, string> = {
  borrador: 'Borrador', ejecucion: 'En ejecución', pruebas: 'En pruebas', cierre: 'En cierre', cerrada: 'Cerrada', trabada: 'Trabada',
};
export const STATE_VARIANT: Record<TaskState, 'neutral' | 'info' | 'warning' | 'success' | 'error'> = {
  borrador: 'neutral', ejecucion: 'info', pruebas: 'warning', cierre: 'warning', cerrada: 'success', trabada: 'error',
};

/** Trabada = el status lo dice (`blocked`) o un gate falla con error y la tarea ya salió de borrador. */
export function taskState(task: Pick<Card, 'status' | 'current_node' | 'gates'>): TaskState {
  const status = task.status;
  if (status === 'closed' || status === 'complete' || task.current_node === 'complete') return 'cerrada';
  if (status === 'blocked') return 'trabada';
  if (status === 'draft') return 'borrador';
  if (task.current_node === 'ritual-testing') return 'pruebas';
  if (task.current_node === 'ritual-closeout' || status === 'ready_for_closeout') return 'cierre';
  return 'ejecucion';
}

/** Recibos que esperan una decisión de una persona: veredicto pendiente. */
export function pendingReceipts(receipts: Receipt[] | undefined): Receipt[] {
  return (receipts ?? []).filter(receipt => receipt.verdict === 'pending');
}

/** Cuerpo de POST /api/review/dispose: la persona acepta o rechaza un recibo (version = revision del recibo). */
export function disposeBody(receipt: Pick<Receipt, 'id' | 'revision'>, verdict: 'accepted' | 'rejected', reason: string, by: string) {
  return {review: receipt.id, verdict, reason: reason.trim(), by: by.trim() || 'humano', version: receipt.revision ?? ''};
}
export const DISPOSE_PATH = '/api/review/dispose';

/** Quién y cuándo decidió un recibo, o null si sigue pendiente. */
export function disposedLine(receipt: Receipt): string | null {
  if (!receipt.disposed_at) return null;
  const verb = receipt.verdict === 'accepted' ? 'Aceptado' : receipt.verdict === 'rejected' ? 'Rechazado' : 'Decidido';
  return `${verb} por ${receipt.disposed_by || '—'} el ${receipt.disposed_at.replace('T', ' ').slice(0, 16)}${receipt.reason ? ` · ${receipt.reason}` : ''}`;
}

// --- Comentarios en la tarea y "Apuntar" (comment add/list/resolve, message send) ---
export const COMMENT_PATHS = {add: '/api/comment/add', resolve: '/api/comment/resolve', list: '/api/comment/list'} as const;
export const NOTE_PATH = '/api/message/send';
export const WHO_KEY = 'deskops-ui-quien';

/** Secciones del texto de la tarea que se pueden citar, por campo del TaskDoc. */
export const FIELD_LABEL: Record<string, string> = {
  why: 'Para qué', goal: 'Qué se entrega', scope: 'Alcance', implementation_path: 'Cómo hacerlo', done_when: 'Está lista cuando',
};

/** GET /api/comment/list de una tarea (`_r` fuerza la recarga al refrescar). */
export function commentListPath(task: string, desk?: string | null, refresh = 0): string {
  const search = new URLSearchParams({task});
  if (desk) search.set('desk', desk);
  if (refresh) search.set('_r', String(refresh));
  return `${COMMENT_PATHS.list}?${search.toString()}`;
}

/** Cuerpo de POST /api/comment/add: `quote` y `field` vacíos comentan la tarea entera. */
export function commentBody(task: string, body: string, author: string, anchor?: {quote: string; field: string} | null) {
  return {task, body: body.trim(), author: author.trim() || 'humano', quote: anchor?.quote.trim() ?? '', field: anchor?.field ?? ''};
}
export function resolveBody(comment: Pick<TaskComment, 'id' | 'revision'>, by: string) {
  return {comment: comment.id, by: by.trim() || 'humano', version: comment.revision};
}
export function openComments(comments: TaskComment[]): number {
  return comments.filter(c => c.status === 'open').length;
}
/** La cita seleccionada, en una línea y acotada, para mostrarla en la lista. */
export function quoteLine(quote: string, max = 160): string {
  const flat = quote.replace(/\s+/g, ' ').trim();
  return flat.length > max ? `${flat.slice(0, max - 1)}…` : flat;
}

/** Cuerpo de POST /api/message/send: una sugerencia al inbox del propio desk, firmada por quien la apunta. */
export function noteSendBody(title: string, text: string, author: string) {
  const who = author.trim() || 'humano';
  return {title: title.trim(), body: `${text.trim()}\n\n— apuntado por ${who} desde la UI`, kind: 'suggestion'};
}
