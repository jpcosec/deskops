// Pantalla Board: columnas del ciclo de vida sobre GET /api/view?vista=board.
// Cada tarjeta responde de un vistazo: de qué trata, quién la tiene, qué falta y cuál es el siguiente paso.
// Un clic abre la pantalla Tarea; lo trabado o con error va arriba.
import {useState} from 'react';
import {Card} from '@astryxdesign/core/Card';
import {ClickableCard} from '@astryxdesign/core/ClickableCard';
import {Avatar} from '@astryxdesign/core/Avatar';
import {Banner} from '@astryxdesign/core/Banner';
import {ProgressBar} from '@astryxdesign/core/ProgressBar';
import {HStack, VStack} from '@astryxdesign/core/Stack';
import {Text} from '@astryxdesign/core/Text';
import {Badge} from '@astryxdesign/core/Badge';
import {Button} from '@astryxdesign/core/Button';
import {TextInput} from '@astryxdesign/core/TextInput';
import {useView, type Board, type Card as TaskCard, type UiConfig} from '../api';
import {filterCards, tagOptions} from '../filter';
import {STATE_LABEL, STATE_VARIANT, TASK_STATES, evidenceCount, holdingGate, taskState, viewSuffix, type TaskState} from '../actions';
import {Loading, NODE_LABEL, Page, ReferenceNotice} from './shared';
import {faltaItems, oneLine} from './falta';

export type ScreenProps = {desk?: string; refreshKey?: number; config?: UiConfig | null};

function tagValue(card: TaskCard, key: string): string | undefined {
  return (card.tags ?? []).find(tag => tag.startsWith(`${key}:`))?.slice(key.length + 1);
}

function Filter({cards, active, setActive, query, setQuery}: {cards: TaskCard[]; active: string[]; setActive: (t: string[]) => void; query: string; setQuery: (q: string) => void}) {
  const toggle = (tag: string) => setActive(active.includes(tag) ? active.filter(t => t !== tag) : [...active, tag]);
  return (
    <HStack gap={2} vAlign="center" wrap="wrap">
      {tagOptions(cards).map(tag => (
        <Button key={tag} size="sm" label={tag} variant={active.includes(tag) ? 'primary' : 'secondary'} onClick={() => toggle(tag)} />
      ))}
      <TextInput label="Buscar tarea" isLabelHidden size="sm" placeholder="Buscar tarea…" value={query} onChange={setQuery} hasClear width={220} />
    </HStack>
  );
}

function TaskCardView({card, onOpen}: {card: TaskCard; onOpen: () => void}) {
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
    <ClickableCard label={`Abrir ${card.title}`} onClick={onOpen} padding={4}>
      <VStack gap={3}>
        <HStack gap={2} vAlign="start">
          <Text weight="semibold" style={{flex: 1}}>{card.title}</Text>
          <Badge label={STATE_LABEL[taskState(card)]} variant={STATE_VARIANT[taskState(card)]} />
          {blocked && taskState(card) !== 'trabada' && <Badge label="Gate con error" variant="warning" />}
          {gate && <Badge label="Lista" variant="success" />}
        </HStack>
        <Text size="sm" color="secondary" style={{display: '-webkit-box', WebkitLineClamp: 3, WebkitBoxOrient: 'vertical', overflow: 'hidden'}}>
          {goal || 'Sin descripción'}
        </Text>
        <VStack gap={1}>
          <ProgressBar label="Evidencia de cierre" isLabelHidden value={evHold} max={Math.max(evTotal, 1)} variant={evHold === evTotal && evTotal > 0 ? 'success' : 'accent'} />
          <Text size="sm" color="secondary">{evTotal === 0 ? 'Sin evidencia declarada' : `${evHold} de ${evTotal} pruebas de cierre cumplidas`}</Text>
        </VStack>
        {falta.length > 0 && (
          <VStack gap={1}>
            <Text size="sm" weight="semibold">Falta</Text>
            {falta.slice(0, 3).map((item, i) => <Text key={i} size="sm" color="secondary">• {item.text.length > 110 ? `${item.text.slice(0, 109)}…` : item.text}</Text>)}
            {falta.length > 3 && <Text size="sm" color="secondary">… y {falta.length - 3} más</Text>}
          </VStack>
        )}
        <Text size="sm" weight="semibold">Siguiente: {next}</Text>
        <HStack gap={2} vAlign="center">
          <Avatar name={owner ?? '?'} size="sm" tooltip={owner ? `Dueño: ${owner}` : 'Sin dueño'} />
          <Text size="sm" color="secondary">{owner ?? 'Sin dueño'}</Text>
          {host && <Badge label={host} variant="neutral" />}
        </HStack>
      </VStack>
    </ClickableCard>
  );
}

export function BoardView({open, desk, refreshKey}: {open: (id: string) => void} & ScreenProps & {onWritten?: () => void}) {
  const state = useView<Board>(viewSuffix('board', {desk, refresh: refreshKey}));
  const [active, setActive] = useState<string[]>([]);
  const [query, setQuery] = useState('');
  const [stateFilter, setStateFilter] = useState<TaskState | null>(null);
  return (
    <Page title="Board" hint="Qué se está haciendo, en qué va y qué falta">
      <Loading state={state}>
        {board => {
          const cards = board.columns.flatMap(column => column.tasks);
          const q = query.trim().toLowerCase();
          const visible = (card: TaskCard) => filterCards([card], active).length > 0 && (!stateFilter || taskState(card) === stateFilter) && (!q || `${card.title} ${card.id}`.toLowerCase().includes(q));
          const stuck = cards.filter(card => taskState(card) === 'trabada');
          return (
            <VStack gap={4}>
              <HStack gap={3} vAlign="center" wrap="wrap">
                <Badge label={`${board.counts.tasks} tareas`} variant="neutral" />
                <Badge label={`${stuck.length} trabadas`} variant={stuck.length ? 'warning' : 'neutral'} />
                <span style={{flex: 1}} />
                <Filter cards={cards} active={active} setActive={setActive} query={query} setQuery={setQuery} />
              </HStack>
              <HStack gap={2} vAlign="center" wrap="wrap">
                <Text size="sm" color="secondary">Estado:</Text>
                {TASK_STATES.map(st => {
                  const n = cards.filter(card => taskState(card) === st).length;
                  return <Button key={st} size="sm" label={`${STATE_LABEL[st]} ${n}`} variant={stateFilter === st ? 'primary' : 'secondary'} onClick={() => setStateFilter(stateFilter === st ? null : st)} />;
                })}
              </HStack>
              {board.errors.length > 0 && (
                <Banner status="error" title={`${board.errors.length} errores en el Board`}>
                  <ReferenceNotice errors={board.errors} label="el Board" />
                </Banner>
              )}
              <HStack gap={4} vAlign="start">
                {board.columns.map(column => {
                  const tasks = column.tasks.filter(visible);
                  return (
                    <VStack key={column.node} gap={3} width={tasks.length ? undefined : 150} style={{flex: tasks.length ? '1 1 360px' : '0 0 150px', minWidth: 0}}>
                      <HStack gap={2} vAlign="center">
                        <Text weight="semibold">{NODE_LABEL[column.node] ?? column.node}</Text>
                        <Badge label={String(column.count)} variant="neutral" />
                      </HStack>
                      {tasks.length === 0 && <Card variant="muted" padding={3}><Text size="sm" color="secondary">Sin tareas</Text></Card>}
                      {tasks.map(card => <TaskCardView key={card.id} card={card} onOpen={() => open(card.id)} />)}
                    </VStack>
                  );
                })}
              </HStack>
              {(board.recent_closures ?? []).length > 0 && (
                <VStack gap={2}>
                  <Text weight="semibold">Cerradas hace poco</Text>
                  {(board.recent_closures ?? []).map(item => (
                    <Text key={item.commit} size="sm" color="secondary">
                      {item.date.slice(0, 10)} · {item.title} · {item.commit}
                    </Text>
                  ))}
                </VStack>
              )}
            </VStack>
          );
        }}
      </Loading>
    </Page>
  );
}
