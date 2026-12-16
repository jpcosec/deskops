// Pantalla Board: plantilla kanban-board de Astryx (columnas Card muted con Layout, StatusDot y conteo, tarjetas Card)
// alimentada con GET /api/view?vista=board. Las columnas son los rituales del ciclo de vida; una tarjeta no se arrastra:
// pasa de columna cuando se cumple su gate (botón Avanzar de la pantalla Tarea).
import {useState} from 'react';
import * as stylex from '@stylexjs/stylex';
import {Layout, LayoutContent, LayoutHeader, HStack, VStack} from '@astryxdesign/core/Layout';
import {Text, Heading} from '@astryxdesign/core/Text';
import {Card} from '@astryxdesign/core/Card';
import {ClickableCard} from '@astryxdesign/core/ClickableCard';
import {Badge} from '@astryxdesign/core/Badge';
import {Button} from '@astryxdesign/core/Button';
import {Avatar} from '@astryxdesign/core/Avatar';
import {Icon} from '@astryxdesign/core/Icon';
import {StatusDot} from '@astryxdesign/core/StatusDot';
import {EmptyState} from '@astryxdesign/core/EmptyState';
import {Banner} from '@astryxdesign/core/Banner';
import {ProgressBar} from '@astryxdesign/core/ProgressBar';
import {Selector} from '@astryxdesign/core/Selector';
import {TextInput} from '@astryxdesign/core/TextInput';
import {Toolbar} from '@astryxdesign/core/Toolbar';
import {Section} from '@astryxdesign/core/Section';
import {InboxIcon} from '@heroicons/react/24/outline';
import {useView, type Board, type Card as TaskCard, type UiConfig} from '../api';
import {filterCards, tagOptions} from '../filter';
import {STATE_LABEL, STATE_VARIANT, TASK_STATES, evidenceCount, holdingGate, taskState, viewSuffix, type TaskState} from '../actions';
import {Loading, NODE_LABEL, ReferenceNotice, ScreenHeader} from './shared';
import {faltaItems, oneLine} from './falta';

export type ScreenProps = {desk?: string; refreshKey?: number; config?: UiConfig | null};

// Ancho común de las columnas, como COLUMN_WIDTH de la plantilla.
const COLUMN_WIDTH = 340;
const SIDE_BY_SIDE = '@media (min-width: 768px)';

const styles = stylex.create({
  boardColumns: {
    flexDirection: {default: 'column', [SIDE_BY_SIDE]: 'row'},
    overflowX: {default: 'hidden', [SIDE_BY_SIDE]: 'auto'},
    overflowY: {default: 'auto', [SIDE_BY_SIDE]: 'hidden'},
    height: '100%',
    padding: 'var(--spacing-4)',
  },
  columnShell: {
    flexShrink: 0,
    flexBasis: {default: 'auto', [SIDE_BY_SIDE]: COLUMN_WIDTH},
    width: {default: '100%', [SIDE_BY_SIDE]: null},
    height: {default: 'auto', [SIDE_BY_SIDE]: '100%'},
  },
  columnEmptyState: {paddingBlock: 'var(--spacing-10)'},
});

const COLUMN_DOT: Record<string, 'neutral' | 'accent' | 'warning' | 'success'> = {
  closed: 'success',
  'ritual-execution': 'accent',
  'ritual-testing': 'warning',
  'ritual-closeout': 'success',
};

function tagValue(card: TaskCard, key: string): string | undefined {
  return (card.tags ?? []).find(tag => tag.startsWith(`${key}:`))?.slice(key.length + 1);
}

/** Contenido de la tarjeta: para qué es, qué falta y el siguiente paso (lo que el dueño necesita de un vistazo). */
function BoardCardBody({card}: {card: TaskCard}) {
  const goal = oneLine(card.goal) || oneLine(card.why);
  const owner = card.owner ?? tagValue(card, 'owner');
  const host = card.host ?? tagValue(card, 'host');
  const falta = faltaItems(card).sort((a, b) => (a.kind === 'evidence' ? -1 : 1) - (b.kind === 'evidence' ? -1 : 1));
  const [evHold, evTotal] = evidenceCount(card);
  const gate = holdingGate(card);
  const blocked = card.gates.some(g => !g.holds && (g.findings ?? []).some(f => f.level === 'error'));
  const next = gate
    ? `Listo: avanzar a ${NODE_LABEL[gate.target] ?? gate.target}`
    : falta[0]?.text.replace(/^Falta /, 'conseguir ').replace(/^Para pasar a ([^:]+): .*/, 'cumplir la regla de paso a $1') ?? 'Sin pendientes';
  return (
    <VStack gap={2}>
      <HStack gap={1} vAlign="center" wrap="wrap">
        <Badge label={STATE_LABEL[taskState(card)]} variant={STATE_VARIANT[taskState(card)]} />
        {blocked && taskState(card) !== 'trabada' && <Badge label="Gate con error" variant="warning" />}
        {gate && <Badge label="Lista" variant="success" />}
      </HStack>
      <VStack gap={1}>
        <Heading level={4} accessibilityLevel={3}>{card.title}</Heading>
        <Text type="supporting" color="secondary" maxLines={3}>{goal || 'Sin descripción'}</Text>
      </VStack>
      <VStack gap={1}>
        <ProgressBar label="Evidencia de cierre" isLabelHidden value={evHold} max={Math.max(evTotal, 1)} variant={evHold === evTotal && evTotal > 0 ? 'success' : 'accent'} />
        <Text type="supporting" color="secondary">{evTotal === 0 ? 'Sin evidencia declarada' : `${evHold} de ${evTotal} pruebas de cierre cumplidas`}</Text>
      </VStack>
      {falta.length > 0 && (
        <VStack gap={0.5}>
          <Text type="supporting" weight="semibold">Falta</Text>
          {falta.slice(0, 3).map((item, i) => (
            <Text key={i} type="supporting" color="secondary">• {item.text.length > 110 ? `${item.text.slice(0, 109)}…` : item.text}</Text>
          ))}
          {falta.length > 3 && <Text type="supporting" color="secondary">… y {falta.length - 3} más</Text>}
        </VStack>
      )}
      <Text type="supporting" weight="semibold">Siguiente: {next}</Text>
      <HStack gap={2} vAlign="center">
        <Avatar name={owner ?? '?'} size="sm" tooltip={owner ? `Dueño: ${owner}` : 'Sin dueño'} />
        <Text type="supporting" color="secondary">{owner ?? 'Sin dueño'}</Text>
        {host && <Badge label={host} variant="neutral" />}
      </HStack>
    </VStack>
  );
}

function BoardColumn({node, title = NODE_LABEL[node] ?? node, count, children}: {node: string; title?: string; count: number; children: React.ReactNode}) {
  return (
    <Card variant="muted" padding={0} xstyle={styles.columnShell}>
      <Layout
        height="fill"
        header={
          <LayoutHeader hasDivider padding={3}>
            <HStack hAlign="between" vAlign="center">
              <HStack gap={2} vAlign="center">
                <StatusDot variant={COLUMN_DOT[node] ?? 'neutral'} label={`${title} estado`} />
                <Heading level={4} accessibilityLevel={2}>{title}</Heading>
              </HStack>
              <Text type="supporting" color="secondary" hasTabularNumbers>{count}</Text>
            </HStack>
          </LayoutHeader>
        }
        content={<LayoutContent padding={2}>{children}</LayoutContent>}
      />
    </Card>
  );
}

export function BoardView({open, desk, refreshKey}: {open: (id: string) => void} & ScreenProps & {onWritten?: () => void}) {
  const state = useView<Board>(viewSuffix('board', {desk, refresh: refreshKey}));
  const [active, setActive] = useState<string[]>([]);
  const [query, setQuery] = useState('');
  const [stateFilter, setStateFilter] = useState<TaskState | null>(null);
  return (
    <Loading state={state}>
      {board => {
        const cards = board.columns.flatMap(column => column.tasks);
        const q = query.trim().toLowerCase();
        const visible = (card: TaskCard) =>
          filterCards([card], active).length > 0 && (!stateFilter || taskState(card) === stateFilter) && (!q || `${card.title} ${card.id}`.toLowerCase().includes(q));
        const stuck = cards.filter(card => taskState(card) === 'trabada');
        const toggle = (tag: string) => setActive(active.includes(tag) ? active.filter(t => t !== tag) : [...active, tag]);
        return (
          <Section height="100%">
            <Layout
              height="fill"
              header={
                <ScreenHeader
                  title="Board"
                  hint="Qué se está haciendo, en qué va y qué falta"
                  actions={
                    <HStack gap={2} vAlign="center" wrap="wrap">
                      <Badge label={`${board.counts.tasks} tareas`} variant="neutral" />
                      <Badge label={`${stuck.length} trabadas`} variant={stuck.length ? 'warning' : 'neutral'} />
                      <Selector
                        label="Estado"
                        isLabelHidden
                        width={180}
                        value={stateFilter ?? ''}
                        onChange={(v: string) => setStateFilter((v || null) as TaskState | null)}
                        options={[
                          {value: '', label: 'Todos los estados'},
                          ...TASK_STATES.map(st => ({value: st, label: `${STATE_LABEL[st]} ${cards.filter(card => taskState(card) === st).length}`})),
                        ]}
                      />
                      <TextInput label="Buscar tarea" isLabelHidden size="sm" placeholder="Buscar tarea…" value={query} onChange={setQuery} hasClear width={220} />
                    </HStack>
                  }
                />
              }
              content={
                <LayoutContent role="main" padding={0}>
                  <VStack gap={0} height="100%">
                    <Toolbar
                      label="Filtros por tag"
                      gap={1}
                      startContent={
                        <HStack gap={1} vAlign="center" wrap="wrap">
                          <Text type="supporting" color="secondary">Tags:</Text>
                          {tagOptions(cards).map(tag => (
                            <Button key={tag} size="sm" label={tag} variant={active.includes(tag) ? 'primary' : 'secondary'} onClick={() => toggle(tag)} />
                          ))}
                        </HStack>
                      }
                    />
                    {board.errors.length > 0 && (
                      <Banner status="error" title={`${board.errors.length} errores en el Board`}>
                        <ReferenceNotice errors={board.errors} label="el Board" />
                      </Banner>
                    )}
                    <HStack gap={4} xstyle={styles.boardColumns}>
                      {board.columns.map(column => {
                        const tasks = column.tasks.filter(visible);
                        return (
                          <BoardColumn key={column.node} node={column.node} count={column.count}>
                            {tasks.length === 0 ? (
                              <EmptyState
                                isCompact
                                xstyle={styles.columnEmptyState}
                                icon={<Icon icon={InboxIcon} size="lg" color="secondary" />}
                                title="Sin tareas"
                                description={`Las tareas en ${NODE_LABEL[column.node] ?? column.node} aparecen aquí.`}
                              />
                            ) : (
                              <VStack gap={2}>
                                {tasks.map(card => (
                                  <ClickableCard key={card.id} label={`Abrir ${card.title}`} onClick={() => open(card.id)} padding={3}>
                                    <BoardCardBody card={card} />
                                  </ClickableCard>
                                ))}
                              </VStack>
                            )}
                          </BoardColumn>
                        );
                      })}
                      <BoardColumn node="closed" title="Cerradas hace poco" count={(board.recent_closures ?? []).length}>
                        {(board.recent_closures ?? []).length === 0 ? (
                          <EmptyState isCompact xstyle={styles.columnEmptyState} icon={<Icon icon={InboxIcon} size="lg" color="secondary" />} title="Nada cerrado" description="Las tareas cerradas aparecen aquí." />
                        ) : (
                          <VStack gap={2}>
                            {(board.recent_closures ?? []).map(item => (
                              <Card key={item.commit} padding={3}>
                                <VStack gap={1}>
                                  <Heading level={4} accessibilityLevel={3}>{item.title}</Heading>
                                  <Text type="supporting" color="secondary">{item.date.slice(0, 10)} · {item.commit}</Text>
                                </VStack>
                              </Card>
                            ))}
                          </VStack>
                        )}
                      </BoardColumn>
                    </HStack>
                  </VStack>
                </LayoutContent>
              }
            />
          </Section>
        );
      }}
    </Loading>
  );
}
