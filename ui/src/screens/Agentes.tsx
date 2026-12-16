// Pantalla Agentes: plantilla incident-console de Astryx (filas densas agrupadas con StatusDot, inspector a la derecha)
// sobre GET /api/view?vista=agents: los workers vivos de Herdr y las últimas corridas del índice.
// Si Herdr no responde se muestra su causa (workers=null + workers_error).
import {useState} from 'react';
import {HStack, VStack} from '@astryxdesign/core/Layout';
import {Heading, Text} from '@astryxdesign/core/Text';
import {Button} from '@astryxdesign/core/Button';
import {Divider} from '@astryxdesign/core/Divider';
import {EmptyState} from '@astryxdesign/core/EmptyState';
import {List, ListItem} from '@astryxdesign/core/List';
import {MetadataList, MetadataListItem} from '@astryxdesign/core/MetadataList';
import {StatusDot} from '@astryxdesign/core/StatusDot';
import {Token} from '@astryxdesign/core/Token';
import {useView, type Agents, type Run, type Worker} from '../api';
import {shortCommit, viewSuffix} from '../actions';
import type {ScreenProps} from './Board';
import {Loading, SplitPage} from './shared';

type Pick = {kind: 'worker'; item: Worker} | {kind: 'run'; item: Run} | null;

const mono = {fontFamily: 'monospace', wordBreak: 'break-all'} as const;
const runKey = (run: Run) => `${run.task_id}-${run.run_id}`;

function GroupHeader({label, count}: {label: string; count: number}) {
  return (
    <HStack gap={2} vAlign="center" padding={3} style={{backgroundColor: 'var(--color-background-muted)'}}>
      <Text type="label" color="secondary">{label}</Text>
      <Text type="supporting" color="secondary">{count}</Text>
    </HStack>
  );
}

export function AgentesView({open, desk, refreshKey}: {open?: (id: string) => void} & ScreenProps) {
  const state = useView<Agents>(viewSuffix('agents', {desk, refresh: refreshKey}));
  const [pick, setPick] = useState<Pick>(null);
  return (
    <Loading state={state}>
      {agents => {
        const selectedId = pick ? (pick.kind === 'worker' ? pick.item.pane : runKey(pick.item)) : null;
        const workers = agents.workers ?? [];
        const inspector = !pick ? null : pick.kind === 'worker' ? (
          <>
            <VStack gap={2}>
              <HStack gap={2} vAlign="center">
                <StatusDot variant={pick.item.status === 'working' ? 'success' : 'neutral'} label={pick.item.status || 'sin estado'} />
                <Text type="supporting" color="secondary" style={mono}>{pick.item.pane}</Text>
                <Token size="sm" label={pick.item.kind} />
              </HStack>
              <Heading level={2}>{pick.item.name || pick.item.pane}</Heading>
            </VStack>
            <Divider />
            <MetadataList columns="single" label={{position: 'start', width: 96}}>
              <MetadataListItem label="Estado"><Text type="body">{pick.item.status || '—'}</Text></MetadataListItem>
              <MetadataListItem label="Carpeta"><Text type="body" style={mono}>{pick.item.cwd}</Text></MetadataListItem>
              <MetadataListItem label="Título"><Text type="body">{pick.item.title || '—'}</Text></MetadataListItem>
            </MetadataList>
          </>
        ) : (
          <>
            <VStack gap={2}>
              <HStack gap={2} vAlign="center">
                <Text type="supporting" color="secondary">{pick.item.run_id || '—'}</Text>
                <Token size="sm" label={pick.item.mode || 'sin modo'} />
              </HStack>
              <Heading level={2}>{pick.item.task_id || 'Corrida sin tarea'}</Heading>
            </VStack>
            {open && pick.item.on_board && pick.item.task_id && (
              <HStack><Button size="sm" label="Abrir tarea" variant="secondary" onClick={() => open(pick.item.task_id)} /></HStack>
            )}
            <Divider />
            <MetadataList columns="single" label={{position: 'start', width: 96}}>
              <MetadataListItem label="Commit"><Text type="body" style={mono}>{shortCommit(pick.item.commit)}</Text></MetadataListItem>
              <MetadataListItem label="Carpeta"><Text type="body" style={mono}>{pick.item.run_dir || '—'}</Text></MetadataListItem>
              <MetadataListItem label="En el Board"><Text type="body">{pick.item.on_board ? 'sí' : 'no'}</Text></MetadataListItem>
            </MetadataList>
          </>
        );
        return (
          <SplitPage
            title="Agentes"
            hint={`workers vivos: ${agents.live_workers === null ? 'no disponible' : agents.live_workers} · corridas en el índice: ${agents.runs_total} (últimas ${agents.runs_limit})`}
            selectedId={selectedId}
            onClose={() => setPick(null)}
            inspectorLabel="Detalle del agente"
            emptyTitle="Nada elegido"
            emptyDescription="Elige un worker o una corrida para ver su detalle."
            inspector={inspector}>
            <VStack gap={0}>
              {agents.errors.filter(e => e.reference !== 'runtime workers').map(e => (
                <Text key={e.reference} type="supporting" color="secondary" style={{padding: 'var(--spacing-3)'}}>{e.reference}: {e.cause}</Text>
              ))}
              <GroupHeader label={agents.workers === null ? 'Workers (herdr no disponible)' : 'Workers vivos'} count={workers.length} />
              {agents.workers === null ? (
                <EmptyState isCompact title="Herdr no está disponible" description={agents.workers_error || 'sin causa'} />
              ) : workers.length === 0 ? (
                <EmptyState isCompact title="Sin workers vivos" description="Herdr responde, pero no hay workers vivos." />
              ) : (
                <List density="compact" hasDividers>
                  {workers.map(w => (
                    <ListItem
                      key={w.pane}
                      label={w.name || w.pane}
                      description={`${w.pane} · ${w.cwd}`}
                      startContent={<StatusDot variant={w.status === 'working' ? 'success' : 'neutral'} label={w.status || 'sin estado'} isPulsing={w.status === 'working'} />}
                      endContent={<Token size="sm" label={w.kind} />}
                      onClick={() => setPick({kind: 'worker', item: w})}
                      isSelected={selectedId === w.pane}
                    />
                  ))}
                </List>
              )}
              <GroupHeader label="Corridas" count={agents.runs.length} />
              {agents.runs.length === 0 ? (
                <EmptyState isCompact title="Sin corridas" description={agents.runs_total ? 'Sin corridas en el rango pedido.' : 'El índice de corridas está vacío o no existe.'} />
              ) : (
                <List density="compact" hasDividers>
                  {agents.runs.map(run => (
                    <ListItem
                      key={runKey(run)}
                      label={run.task_id || '—'}
                      description={`${run.run_dir || '—'} · commit ${shortCommit(run.commit)} · ${run.run_id || '—'}`}
                      endContent={<Token size="sm" label={run.mode || '—'} />}
                      onClick={() => setPick({kind: 'run', item: run})}
                      isSelected={selectedId === runKey(run)}
                    />
                  ))}
                </List>
              )}
            </VStack>
          </SplitPage>
        );
      }}
    </Loading>
  );
}
