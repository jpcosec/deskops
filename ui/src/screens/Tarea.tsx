// Pantalla Tarea: TaskDoc de GET /api/view/task?id=… con gates, recibos (task.receipts)
// y la escritura Avanzar (POST /api/advance/task, guarda = revision de la vista), más
// lo que el shell vanilla mostraba y la app no: frontmatter, herencia y dependencias
// navegables, átomos, referencias y archivos, y los enlaces a Workbench e Inspect.
import {useState} from 'react';
import {Card} from '@astryxdesign/core/Card';
import {ClickableCard} from '@astryxdesign/core/ClickableCard';
import {Layout, LayoutHeader, LayoutContent, LayoutPanel, VStack, HStack, StackItem} from '@astryxdesign/core/Layout';
import {Heading, Text} from '@astryxdesign/core/Text';
import {Badge} from '@astryxdesign/core/Badge';
import {Button} from '@astryxdesign/core/Button';
import {Divider} from '@astryxdesign/core/Divider';
import {Banner} from '@astryxdesign/core/Banner';
import {Markdown} from '@astryxdesign/core/Markdown';
import {Dialog, DialogHeader} from '@astryxdesign/core/Dialog';
import {LayoutFooter} from '@astryxdesign/core/Layout';
import {Link} from '@astryxdesign/core/Link';
import {Icon} from '@astryxdesign/core/Icon';
import {List, ListItem} from '@astryxdesign/core/List';
import {MetadataList, MetadataListItem} from '@astryxdesign/core/MetadataList';
import {ProgressBar} from '@astryxdesign/core/ProgressBar';
import {StatusDot} from '@astryxdesign/core/StatusDot';
import {Token} from '@astryxdesign/core/Token';
import {TextInput} from '@astryxdesign/core/TextInput';
import {useMediaQuery} from '@astryxdesign/core/hooks';
import {ArrowLeftIcon} from '@heroicons/react/24/outline';
import {faltaItems, cleanMd} from './falta';
import {CamposDelTipo} from './CamposDelTipo';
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
import {CommentsPanel, FieldWithPins, currentSelection, useComments, type Anchor, type Comments} from './Comentarios';
import {ActionStatus, AtomList, ConfirmDialog, ExtLink, GateBoxes, Loading, NODE_LABEL, Page, PillList, ReferenceNotice, Section, List as List_} from './shared';
import type {ScreenProps} from './Board';

function Md({text}: {text?: string}) {
  const clean = cleanMd(text);
  return clean ? <Markdown>{clean}</Markdown> : <Text color="secondary">—</Text>;
}

type Status = {kind: 'pending' | 'ok' | 'error'; message: string} | null;
type Decision = {receipt: Receipt; verdict: 'accepted' | 'rejected'} | null;

/** Diálogo de decisión humana sobre un recibo (DialogFormDialog): quién decide y por qué (el motivo es obligatorio al rechazar). */
function DecisionDialog({decision, onCancel, onOk}: {decision: Decision; onCancel: () => void; onOk: (by: string, reason: string) => void}) {
  const [by, setBy] = useState(() => localStorage.getItem(WHO_KEY) ?? '');
  const [reason, setReason] = useState('');
  const reject = decision?.verdict === 'rejected';
  const ready = by.trim() !== '' && (!reject || reason.trim() !== '');
  return (
    <Dialog isOpen={decision !== null} onOpenChange={(v: boolean) => { if (!v) onCancel(); }} purpose="form" width={480}>
      <Layout
        header={<DialogHeader title={`${reject ? 'Rechazar' : 'Aceptar'} ${decision?.receipt.kind ?? ''}`} subtitle={decision?.receipt.id} onOpenChange={() => onCancel()} />}
        content={
          <LayoutContent>
            <VStack gap={4}>
              <TextInput label="Tu nombre" value={by} onChange={setBy} />
              <TextInput label={reject ? 'Motivo (obligatorio)' : 'Motivo (opcional)'} value={reason} onChange={setReason} />
            </VStack>
          </LayoutContent>
        }
        footer={
          <LayoutFooter>
            <HStack gap={2} hAlign="end">
              <Button label="Cancelar" variant="secondary" onClick={onCancel} />
              <Button label={reject ? 'Rechazar' : 'Aceptar'} variant="primary" isDisabled={!ready} onClick={() => { localStorage.setItem(WHO_KEY, by.trim()); onOk(by, reason); }} />
            </HStack>
          </LayoutFooter>
        }
      />
    </Dialog>
  );
}

export function TareaView({taskId, onReview, onBack, open, desk, refreshKey, config, onWritten}: {taskId: string | null; onReview?: () => void; onBack?: () => void; open?: (id: string) => void} & ScreenProps & {onWritten?: () => void}) {
  const state = useView<TaskView>(taskId ? viewSuffix('task', {desk, id: taskId, refresh: refreshKey}) : null);
  const [status, setStatus] = useState<Status>(null);
  const [confirming, setConfirming] = useState(false);
  const [decision, setDecision] = useState<Decision>(null);
  const [selection, setSelection] = useState<Anchor | null>(null);
  const comments = useComments(taskId ?? '', desk, refreshKey ?? 0, () => setSelection(null));
  const isNarrow = useMediaQuery('(max-width: 1024px)', true);
  if (!taskId) {
    return (
      <Page title="Tarea" hint="Elige una tarea en el Board">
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
      : <Text key={id} type="supporting">{id}</Text>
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

        const details = (
          <VStack gap={10}>
            <VStack gap={4}>
              <Heading level={3}>Detalles</Heading>
              <MetadataList>
                <MetadataListItem label="Estado"><Badge label={STATE_LABEL[tstate]} variant={STATE_VARIANT[tstate]} /></MetadataListItem>
                <MetadataListItem label="Ritual"><Text type="body">{NODE_LABEL[task.current_node] ?? task.current_node}</Text></MetadataListItem>
                <MetadataListItem label="Status"><Text type="body">{task.status}</Text></MetadataListItem>
                <MetadataListItem label="Tipo"><Text type="body">{task.task_type}</Text></MetadataListItem>
                <MetadataListItem label="Gates"><Text type="body">{task.gates_holding}/{task.gates_total}</Text></MetadataListItem>
                <MetadataListItem label="Evidencia"><Text type="body">{evHold}/{evTotal}</Text></MetadataListItem>
                <MetadataListItem label="Tags">
                  <HStack gap={1} wrap="wrap">
                    {(task.tags ?? []).length ? (task.tags ?? []).map(tag => <Token key={tag} label={tag} size="sm" />) : <Text type="body">—</Text>}
                  </HStack>
                </MetadataListItem>
                <MetadataListItem label="Revisión"><Text type="supporting" color="secondary">{shortRevision(view.revision)}</Text></MetadataListItem>
              </MetadataList>
            </VStack>
            <CamposDelTipo task={task.id} />
            <VStack gap={4}>
              <Heading level={3}>Elementos enlazados</Heading>
              <VStack gap={1}>
                {[...(task.inherits_from ?? []).map(id => ({id, rel: 'hereda de'})), ...task.depends_on.map(id => ({id, rel: 'depende de'}))].map(item => (
                  <ClickableCard key={`${item.rel}-${item.id}`} label={`Abrir ${item.id}`} padding={3} onClick={() => open?.(item.id)}>
                    <VStack gap={0}>
                      <Text type="supporting" color="secondary">{item.rel}</Text>
                      <Text type="body" weight="semibold">{item.id}</Text>
                    </VStack>
                  </ClickableCard>
                ))}
                {!(task.inherits_from ?? []).length && !task.depends_on.length && <Text type="supporting" color="secondary">Sin herencia ni dependencias.</Text>}
              </VStack>
            </VStack>
            <VStack gap={4}>
              <Heading level={3}>Frontmatter</Heading>
              <Text type="supporting" color="secondary" style={{fontFamily: 'monospace', whiteSpace: 'pre-wrap'}}>{frontmatterLines(task).join('\n')}</Text>
            </VStack>
          </VStack>
        );

        return (
          <Layout
            height="fill"
            contentWidth={1260}
            header={
              <LayoutHeader padding={6} hasDivider>
                <VStack gap={4}>
                  <HStack gap={4} vAlign="start" hAlign="between" wrap="wrap">
                    <VStack gap={2}>
                      <HStack gap={4} vAlign="center" wrap="wrap">
                        <Link href="#" type="supporting" color="secondary" onClick={(e: {preventDefault?: () => void}) => { e?.preventDefault?.(); onBack?.(); }}>
                          <HStack as="span" gap={1} vAlign="center"><Icon icon={ArrowLeftIcon} size="sm" />Board</HStack>
                        </Link>
                        <Text type="supporting" color="secondary">{task.id}</Text>
                      </HStack>
                      <Heading level={1} maxLines={2}>{task.title}</Heading>
                    </VStack>
                    <HStack gap={2} vAlign="center" wrap="wrap">
                      <ExtLink href={workbenchHref(config, task.id)}>Workbench ↗</ExtLink>
                      <ExtLink href={inspectHref(config, task.id)}>Inspeccionar ↗</ExtLink>
                      {onReview && <Button label="Revisar" variant="secondary" onClick={onReview} />}
                      <Button
                        label={gate ? `Avanzar a ${gate.target}` : 'Avanzar'}
                        variant="primary"
                        isDisabled={blockReason !== null || status?.kind === 'pending'}
                        onClick={() => setConfirming(true)}
                      />
                    </HStack>
                  </HStack>
                  <HStack gap={2} vAlign="center" wrap="wrap">
                    <StatusDot variant={tstate === 'trabada' ? 'error' : tstate === 'cerrada' ? 'success' : 'accent'} label={STATE_LABEL[tstate]} />
                    <Badge label={STATE_LABEL[tstate]} variant={STATE_VARIANT[tstate]} />
                    {waiting.length > 0 && <Badge label={`Espera tu decisión (${waiting.length})`} variant="warning" />}
                    {blockReason && <Text type="supporting" color="secondary">{blockReason}</Text>}
                  </HStack>
                </VStack>
              </LayoutHeader>
            }
            content={
              <LayoutContent padding={6} role="main">
                <VStack gap={6} onMouseUp={() => setSelection(currentSelection())}>
                  <ActionStatus status={status} />
                  {task.on_board === false && <Text type="supporting" color="secondary">Esta tarea no está en desk/tasks/Board.md.</Text>}
                  <ReferenceNotice errors={view.errors} label="esta tarea" />
                  <Banner status={falta.length ? 'warning' : 'success'} title={falta.length ? `Qué falta (${falta.length})` : 'No falta nada: lista para avanzar'}
                    description={falta.length ? <VStack gap={1}>{falta.map((f, i) => <Text key={i} type="supporting">• {f.text}</Text>)}</VStack> : undefined} />
                  {([
                    ['why', 'Para qué', task.why], ['goal', 'Qué se entrega', task.goal], ['scope', 'Alcance', task.scope],
                    ['implementation_path', 'Cómo hacerlo', task.implementation_path], ['done_when', 'Está lista cuando', task.done_when],
                  ] as const).map(([field, title, text]) => (
                    <Section key={field} title={title}>
                      <FieldWithPins field={field} comments={comments}>
                        <div data-field={field}><Md text={text} /></div>
                      </FieldWithPins>
                    </Section>
                  ))}
                  <Section title="Se valida con"><List_ items={task.validation} /></Section>
                  <Divider />
                  <VStack gap={4}>
                    <Heading level={2}>Evidencia de cierre · {evHold} de {evTotal}</Heading>
                    <ProgressBar label="Evidencia de cierre" isLabelHidden value={evHold} max={Math.max(evTotal, 1)} variant={evHold === evTotal && evTotal > 0 ? 'success' : 'accent'} />
                    <List density="compact" hasDividers>
                      {task.closeout.evidence.map(item => (
                        <ListItem
                          key={item.gate}
                          label={item.gate}
                          description={(item.findings ?? []).map(f => f.message).join(' · ') || undefined}
                          startContent={<StatusDot variant={item.state === 'holds' ? 'success' : item.state === 'failing' ? 'error' : 'neutral'} label={item.state} />}
                          endContent={<Badge label={item.state} variant={item.state === 'holds' ? 'success' : item.state === 'failing' ? 'error' : 'neutral'} />}
                        />
                      ))}
                    </List>
                  </VStack>
                  <Divider />
                  <Section title={`Gates · ${task.gates_holding}/${task.gates_total}`}><GateBoxes task={task} /></Section>
                  <Divider />
                  <VStack gap={4}>
                    <Heading level={2}>Recibos de revisión</Heading>
                    {(task.receipts ?? []).length === 0 ? (
                      <Text color="secondary">Sin recibos.</Text>
                    ) : (
                      task.receipts.map(receipt => (
                        <Card key={receipt.id} padding={3} variant="muted">
                          <VStack gap={1}>
                            <HStack gap={2} wrap="wrap" vAlign="center">
                              <Badge label={receipt.kind} variant="neutral" />
                              <Badge label={receipt.verdict} variant={receipt.verdict === 'accepted' ? 'success' : receipt.verdict === 'rejected' ? 'error' : 'neutral'} />
                              <Badge label={receipt.anchor_state} variant={receipt.anchor_state === 'intact' ? 'neutral' : 'warning'} />
                              <Text type="supporting" color="secondary">{receipt.created_at}</Text>
                            </HStack>
                            <Text type="supporting" style={{fontFamily: 'monospace', wordBreak: 'break-all'}}>{receiptLine(receipt)}</Text>
                            {receipt.summary && <Text type="supporting" color="secondary">{receipt.summary}</Text>}
                            {disposedLine(receipt) && <Text type="supporting">{disposedLine(receipt)}</Text>}
                            {receipt.verdict === 'pending' && (
                              <HStack gap={2}>
                                <Button size="sm" label="Aceptar" isDisabled={status?.kind === 'pending'} onClick={() => setDecision({receipt, verdict: 'accepted'})} />
                                <Button size="sm" variant="secondary" label="Rechazar" isDisabled={status?.kind === 'pending'} onClick={() => setDecision({receipt, verdict: 'rejected'})} />
                              </HStack>
                            )}
                          </VStack>
                        </Card>
                      ))
                    )}
                  </VStack>
                  <Divider />
                  <Section title="Píldoras"><PillList task={task} /></Section>
                  <Section title="Átomos"><AtomList task={task} /></Section>
                  <Section title="Referencias y archivos">
                    <VStack gap={2}>
                      <HStack gap={2} wrap="wrap">
                        <Text type="supporting" color="secondary">referencias:</Text>
                        {task.references.length ? task.references.map(ref => <Token key={ref} label={ref} size="sm" />) : <Text type="supporting">ninguna</Text>}
                      </HStack>
                      <HStack gap={2} wrap="wrap">
                        <Text type="supporting" color="secondary">archivos:</Text>
                        {task.files.length ? task.files.map(file => <Token key={file} label={file} size="sm" />) : <Text type="supporting">ninguno</Text>}
                      </HStack>
                    </VStack>
                  </Section>
                  <Section title="Historial del ciclo"><List_ items={task.history} /></Section>
                  <Divider />
                  <CommentsPanel comments={comments} selection={selection} onClearSelection={() => setSelection(null)} />
                  {isNarrow && (<><Divider />{details}</>)}
                </VStack>
                <DecisionDialog key={decision?.receipt.id ?? 'none'} decision={decision} onCancel={() => setDecision(null)} onOk={(by, reason) => void decide(by, reason)} />
                <ConfirmDialog
                  open={confirming}
                  title="Avanzar tarea"
                  body={advanceConfirmBody(task, view.revision)}
                  okLabel="Avanzar"
                  onCancel={() => setConfirming(false)}
                  onOk={() => void advance(view)}
                />
              </LayoutContent>
            }
            end={!isNarrow ? <LayoutPanel width={340} padding={6} role="complementary" hasDivider>{details}</LayoutPanel> : undefined}
          />
        );
      }}
    </Loading>
  );
}
