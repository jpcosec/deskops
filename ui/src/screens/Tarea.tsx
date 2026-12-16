// Pantalla Tarea: TaskDoc de GET /api/view/task?id=… con gates, recibos (task.receipts)
// y la escritura Avanzar (POST /api/advance/task, guarda = revision de la vista), más
// lo que el shell vanilla mostraba y la app no: frontmatter, herencia y dependencias
// navegables, átomos, referencias y archivos, y los enlaces a Workbench e Inspect.
import {useState} from 'react';
import {Card} from '@astryxdesign/core/Card';
import {HStack, VStack} from '@astryxdesign/core/Stack';
import {Heading, Text} from '@astryxdesign/core/Text';
import {Badge} from '@astryxdesign/core/Badge';
import {Button} from '@astryxdesign/core/Button';
import {Divider} from '@astryxdesign/core/Divider';
import {Banner} from '@astryxdesign/core/Banner';
import {Markdown} from '@astryxdesign/core/Markdown';
import {Dialog} from '@astryxdesign/core/Dialog';
import {TextInput} from '@astryxdesign/core/TextInput';
import {faltaItems, cleanMd} from './falta';
import {postJson, useView, type Receipt, type TaskView, type UiConfig} from '../api';
import {
  ADVANCE_PATH,
  DISPOSE_PATH,
  STATE_LABEL,
  STATE_VARIANT,
  disposeBody,
  disposedLine,
  pendingReceipts,
  taskState,
  advanceBlockReason,
  advanceBody,
  advanceConfirmBody,
  evidenceCount,
  formatActionError,
  frontmatterLines,
  holdingGate,
  inspectHref,
  postPath,
  WHO_KEY,
  receiptLine,
  shortRevision,
  viewSuffix,
  workbenchHref,
} from '../actions';
import {CommentsPanel, currentSelection, type Anchor} from './Comentarios';
import {ActionStatus, AtomList, ConfirmDialog, ExtLink, GateBoxes, List, Loading, NODE_LABEL, Page, PillList, ReferenceNotice, Section} from './shared';
import type {ScreenProps} from './Board';

function Md({text}: {text?: string}) {
  const clean = cleanMd(text);
  return clean ? <Markdown>{clean}</Markdown> : <Text color="secondary">—</Text>;
}

type Status = {kind: 'pending' | 'ok' | 'error'; message: string} | null;
type Decision = {receipt: Receipt; verdict: 'accepted' | 'rejected'} | null;

/** Diálogo de decisión humana sobre un recibo: quién decide y por qué (el motivo es obligatorio al rechazar). */
function DecisionDialog({decision, onCancel, onOk}: {decision: Decision; onCancel: () => void; onOk: (by: string, reason: string) => void}) {
  const [by, setBy] = useState(() => localStorage.getItem(WHO_KEY) ?? '');
  const [reason, setReason] = useState('');
  const reject = decision?.verdict === 'rejected';
  const ready = by.trim() !== '' && (!reject || reason.trim() !== '');
  return (
    <Dialog isOpen={decision !== null} onOpenChange={(v: boolean) => { if (!v) onCancel(); }} width={460}>
      <VStack gap={3} padding={2}>
        <Text weight="semibold">{reject ? 'Rechazar' : 'Aceptar'} {decision?.receipt.kind}</Text>
        <Text size="sm" color="secondary" style={{fontFamily: 'monospace', wordBreak: 'break-all'}}>{decision?.receipt.id}</Text>
        <TextInput label="Tu nombre" value={by} onChange={setBy} />
        <TextInput label={reject ? 'Motivo (obligatorio)' : 'Motivo (opcional)'} value={reason} onChange={setReason} />
        <HStack gap={2}>
          <span style={{flex: 1}} />
          <Button label="Cancelar" variant="secondary" onClick={onCancel} />
          <Button label={reject ? 'Rechazar' : 'Aceptar'} isDisabled={!ready} onClick={() => { localStorage.setItem(WHO_KEY, by.trim()); onOk(by, reason); }} />
        </HStack>
      </VStack>
    </Dialog>
  );
}

export function TareaView({taskId, onReview, open, desk, refreshKey, config, onWritten}: {taskId: string | null; onReview?: () => void; open?: (id: string) => void} & ScreenProps & {onWritten?: () => void}) {
  const state = useView<TaskView>(taskId ? viewSuffix('task', {desk, id: taskId, refresh: refreshKey}) : null);
  const [status, setStatus] = useState<Status>(null);
  const [confirming, setConfirming] = useState(false);
  const [decision, setDecision] = useState<Decision>(null);
  const [selection, setSelection] = useState<Anchor | null>(null);
  if (!taskId) {
    return (
      <Page title="Tarea" hint="Work Item Detail · elige una tarea en el Board">
        <Text color="secondary">Ninguna tarea seleccionada.</Text>
      </Page>
    );
  }

  const advance = async (view: TaskView) => {
    setConfirming(false);
    setStatus({kind: 'pending', message: 'Avanzando…'});
    const {status: code, body} = await postJson(postPath(ADVANCE_PATH, desk), advanceBody(view.task.id, view.revision));
    if (code === 200) {
      const node = (body as {current_node?: string} | null)?.current_node ?? '';
      setStatus({kind: 'ok', message: `Avanzó a ${node}.`});
      state.reload();
      onWritten?.();
      return;
    }
    setStatus({kind: 'error', message: formatActionError(code, body)});
  };

  const decide = async (by: string, reason: string) => {
    if (!decision) return;
    const {receipt, verdict} = decision;
    setDecision(null);
    setStatus({kind: 'pending', message: 'Guardando la decisión…'});
    const text = reason.trim() || (verdict === 'accepted' ? 'Aceptado desde la UI' : '');
    const {status: code, body} = await postJson(postPath(DISPOSE_PATH, desk), disposeBody(receipt, verdict, text, by));
    if (code === 200) {
      setStatus({kind: 'ok', message: `${verdict === 'accepted' ? 'Aceptado' : 'Rechazado'}: ${receipt.id}.`});
    } else if (code === 409) {
      setStatus({kind: 'error', message: `${formatActionError(code, body)} Se recargó la tarea; revisa y vuelve a decidir.`});
    } else {
      setStatus({kind: 'error', message: formatActionError(code, body)});
      return;
    }
    state.reload();
    onWritten?.();
  };

  const taskLink = (id: string) => (
    open
      ? <Button key={id} size="sm" label={id} variant="secondary" onClick={() => open(id)} />
      : <Text key={id} size="sm" style={{fontFamily: 'monospace'}}>{id}</Text>
  );

  return (
    <Loading state={state}>
      {view => {
        const task = view.task;
        const gate = holdingGate(task);
        const blockReason = advanceBlockReason(task);
        const [evHold, evTotal] = evidenceCount(task);
        const falta = faltaItems(task);
        const tstate = taskState(task);
        const waiting = pendingReceipts(task.receipts);
        return (
          <Page
            title="Tarea"
            hint={task.id}
            actions={
              <HStack gap={2} wrap="wrap">
                <ExtLink href={workbenchHref(config, task.id)}>Workbench ↗</ExtLink>
                <ExtLink href={inspectHref(config, task.id)}>Inspeccionar ↗</ExtLink>
                {onReview && <Button label="Revisar" variant="secondary" onClick={onReview} />}
                <Button
                  label={gate ? `Avanzar a ${gate.target}` : 'Avanzar'}
                  isDisabled={blockReason !== null || status?.kind === 'pending'}
                  onClick={() => setConfirming(true)}
                />
              </HStack>
            }>
            <VStack gap={4}>
              <ActionStatus status={status} />
              {blockReason && <Text color="secondary" size="sm">{blockReason}</Text>}
              {task.on_board === false && <Text color="secondary" size="sm">Esta tarea no está en desk/tasks/Board.md.</Text>}
              <ReferenceNotice errors={view.errors} label="esta tarea" />
              <HStack gap={5} vAlign="start">
                <VStack gap={5} width="66%" onMouseUp={() => setSelection(currentSelection())}>
                  <VStack gap={1}>
                    <HStack gap={2} vAlign="center">
                      <Badge label={STATE_LABEL[tstate]} variant={STATE_VARIANT[tstate]} />
                      {waiting.length > 0 && <Badge label={`Espera tu decisión (${waiting.length})`} variant="warning" />}
                    </HStack>
                    <Heading level={3}>{task.title}</Heading>
                    <Text color="secondary" size="sm" style={{fontFamily: 'monospace'}}>{task.id}</Text>
                  </VStack>
                  <Banner status={falta.length ? 'warning' : 'success'} title={falta.length ? `Qué falta (${falta.length})` : 'No falta nada: lista para avanzar'}
                    description={falta.length ? <VStack gap={1}>{falta.map((f, i) => <Text key={i} size="sm">• {f.text}</Text>)}</VStack> : undefined} />
                  <Section title="Para qué"><div data-field="why"><Md text={task.why} /></div></Section>
                  <Section title="Qué se entrega"><div data-field="goal"><Md text={task.goal} /></div></Section>
                  <Section title="Alcance"><div data-field="scope"><Md text={task.scope} /></div></Section>
                  <Section title="Cómo hacerlo"><div data-field="implementation_path"><Md text={task.implementation_path} /></div></Section>
                  <Section title="Se valida con"><List items={task.validation} /></Section>
                  <Section title="Está lista cuando"><div data-field="done_when"><Md text={task.done_when} /></div></Section>
                  <Divider />
                  <Section title="Herencia y dependencias">
                    <VStack gap={2}>
                      <HStack gap={2} wrap="wrap">
                        <Text size="sm" color="secondary">hereda de:</Text>
                        {(task.inherits_from ?? []).length ? (task.inherits_from ?? []).map(taskLink) : <Text size="sm">ninguna</Text>}
                      </HStack>
                      <HStack gap={2} wrap="wrap">
                        <Text size="sm" color="secondary">depende de:</Text>
                        {task.depends_on.length ? task.depends_on.map(taskLink) : <Text size="sm">ninguna</Text>}
                      </HStack>
                    </VStack>
                  </Section>
                  <Section title={`Gates y evidencia · gates ${task.gates_holding}/${task.gates_total} · evidencia ${evHold}/${evTotal}`}><GateBoxes task={task} /></Section>
                  <Section title="Píldoras"><PillList task={task} /></Section>
                  <Section title="Átomos"><AtomList task={task} /></Section>
                  <Section title="Referencias y archivos">
                    <VStack gap={2}>
                      <HStack gap={2} wrap="wrap">
                        <Text size="sm" color="secondary">referencias:</Text>
                        {task.references.length ? task.references.map(ref => <Badge key={ref} label={ref} variant="neutral" />) : <Text size="sm">ninguna</Text>}
                      </HStack>
                      <HStack gap={2} wrap="wrap">
                        <Text size="sm" color="secondary">archivos:</Text>
                        {task.files.length ? task.files.map(file => <Badge key={file} label={file} variant="neutral" />) : <Text size="sm">ninguno</Text>}
                      </HStack>
                    </VStack>
                  </Section>
                  <Section title="Historial del ciclo"><List items={task.history} /></Section>
                </VStack>
                <VStack gap={4} width="34%">
                  <Section title="Estado"><Text>{STATE_LABEL[tstate]} · {NODE_LABEL[task.current_node] ?? task.current_node} · {task.status}</Text></Section>
                  <CommentsPanel taskId={task.id} desk={desk} refreshKey={refreshKey ?? 0} selection={selection} onClearSelection={() => setSelection(null)} />
                  <Section title="Tipo"><Text>{task.task_type}</Text></Section>
                  <Section title="Responsable y tags"><List items={task.tags ?? []} /></Section>
                  <Section title="Evidencia declarada">
                    <HStack gap={2} wrap="wrap">
                      {task.closeout.evidence.map(item => (
                        <Badge key={item.gate} label={`${item.gate}: ${item.state}`} variant={item.state === 'holds' ? 'success' : item.state === 'failing' ? 'error' : 'neutral'} />
                      ))}
                    </HStack>
                  </Section>
                  <Section title="Recibos de revisión">
                    {(task.receipts ?? []).length === 0 ? (
                      <Text color="secondary">Sin recibos.</Text>
                    ) : (
                      <VStack gap={2}>
                        {task.receipts.map(receipt => (
                          <Card key={receipt.id} padding={3}>
                            <VStack gap={1}>
                              <HStack gap={2} wrap="wrap">
                                <Badge label={receipt.kind} variant="neutral" />
                                <Badge label={receipt.verdict} variant={receipt.verdict === 'accepted' ? 'success' : receipt.verdict === 'rejected' ? 'error' : 'neutral'} />
                                <Badge label={receipt.anchor_state} variant={receipt.anchor_state === 'intact' ? 'neutral' : 'warning'} />
                                <Text size="sm" color="secondary">{receipt.created_at}</Text>
                              </HStack>
                              <Text size="sm" style={{fontFamily: 'monospace', wordBreak: 'break-all'}}>{receiptLine(receipt)}</Text>
                              {receipt.summary && <Text size="sm" color="secondary">{receipt.summary}</Text>}
                              {disposedLine(receipt) && <Text size="sm">{disposedLine(receipt)}</Text>}
                              {receipt.verdict === 'pending' && (
                                <HStack gap={2}>
                                  <Button size="sm" label="Aceptar" isDisabled={status?.kind === 'pending'} onClick={() => setDecision({receipt, verdict: 'accepted'})} />
                                  <Button size="sm" variant="secondary" label="Rechazar" isDisabled={status?.kind === 'pending'} onClick={() => setDecision({receipt, verdict: 'rejected'})} />
                                </HStack>
                              )}
                            </VStack>
                          </Card>
                        ))}
                      </VStack>
                    )}
                  </Section>
                  <Section title="Frontmatter"><Text size="sm" style={{fontFamily: 'monospace', whiteSpace: 'pre-wrap'}}>{frontmatterLines(task).join('\n')}</Text></Section>
                  <Text size="sm" color="secondary" style={{fontFamily: 'monospace'}}>revisión {shortRevision(view.revision)}</Text>
                </VStack>
              </HStack>
              <DecisionDialog key={decision?.receipt.id ?? 'none'} decision={decision} onCancel={() => setDecision(null)} onOk={(by, reason) => void decide(by, reason)} />
              <ConfirmDialog
                open={confirming}
                title="Avanzar tarea"
                body={advanceConfirmBody(task, view.revision)}
                okLabel="Avanzar"
                onCancel={() => setConfirming(false)}
                onOk={() => void advance(view)}
              />
            </VStack>
          </Page>
        );
      }}
    </Loading>
  );
}
