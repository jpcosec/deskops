// Pantalla Fases: plantilla dashboard-progress de Astryx (cabecera, paneles de avance en Grid, tabla con ProgressBar y
// lista de riesgos) sobre GET /api/view?vista=board. Sin gráficos de recharts: el Board no trae fechas ni puntos.
import {HStack, StackItem, VStack} from '@astryxdesign/core/Layout';
import {Grid} from '@astryxdesign/core/Grid';
import {Heading, Text} from '@astryxdesign/core/Text';
import {Badge} from '@astryxdesign/core/Badge';
import {ProgressBar} from '@astryxdesign/core/ProgressBar';
import {EmptyState} from '@astryxdesign/core/EmptyState';
import {List, ListItem} from '@astryxdesign/core/List';
import {StatusDot} from '@astryxdesign/core/StatusDot';
import {Table, proportional, type TableColumn} from '@astryxdesign/core/Table';
import {useView, type Board} from '../api';
import {viewSuffix} from '../actions';
import type {ScreenProps} from './Board';
import {Loading, Page} from './shared';

type Phase = Board['phases'][number];

function Panel({title, value, done, total, hint}: {title: string; value: string; done: number; total: number; hint: string}) {
  return (
    <VStack gap={3}>
      <Heading level={3}>{title}</Heading>
      <Heading level={1}>{value}</Heading>
      <ProgressBar label={title} isLabelHidden value={done} max={Math.max(total, 1)} variant={total > 0 && done === total ? 'success' : 'accent'} />
      <Text type="supporting" color="secondary">{hint}</Text>
    </VStack>
  );
}

export function FasesView({desk, refreshKey}: ScreenProps) {
  const state = useView<Board>(viewSuffix('board', {desk, refresh: refreshKey}));
  return (
    <Page title="Fases" hint="Avance del Board y de sus fases">
      <Loading state={state}>
        {board => {
          const closed = board.phases.filter(p => p.complete).length;
          const columns: TableColumn<Phase>[] = [
            {key: 'id', header: 'Fase', width: proportional(2), renderCell: (p: Phase) => <Text type="body" weight="semibold">{p.id}</Text>},
            {key: 'state', header: 'Estado', width: proportional(1), renderCell: (p: Phase) => <Badge label={p.complete ? 'completa' : 'abierta'} variant={p.complete ? 'success' : 'neutral'} />},
            {
              key: 'progress',
              header: 'Avance',
              width: proportional(2),
              renderCell: (p: Phase) => {
                const done = p.tasks.filter(t => t.complete).length;
                return (
                  <VStack gap={1}>
                    <ProgressBar label={`Avance de ${p.id}`} isLabelHidden value={done} max={Math.max(p.tasks.length, 1)} variant={p.complete ? 'success' : 'accent'} />
                    <Text type="supporting" color="secondary" hasTabularNumbers>{done} de {p.tasks.length} tareas</Text>
                  </VStack>
                );
              },
            },
          ];
          return (
            <VStack gap={6}>
              <Grid gap={10} columns={{minWidth: 240, max: 4}}>
                <Panel title="Tareas en el Board" value={String(board.counts.tasks)} done={board.counts.tasks} total={board.counts.tasks} hint="en los rituales del ciclo" />
                <Panel title="Compuertas que se cumplen" value={`${board.counts.gates_holding}/${board.counts.gates_total}`} done={board.counts.gates_holding} total={board.counts.gates_total} hint="listas para avanzar" />
                <Panel title="Fases cerradas" value={`${closed}/${board.phases.length}`} done={closed} total={board.phases.length} hint="fases declaradas por el Board" />
                <Panel title="Errores de la vista" value={String(board.errors.length)} done={0} total={0} hint="referencias que no resuelven" />
              </Grid>
              <VStack gap={4}>
                  <Heading level={2}>Fases del Board</Heading>
                  {board.phases.length === 0 ? (
                    <EmptyState isCompact title="Sin fases" description="El Board no declara fases." />
                  ) : (
                    <Table data={board.phases} columns={columns} idKey="id" density="balanced" dividers="rows" />
                  )}
              </VStack>
              {board.phases.length > 0 && (
                <VStack gap={4}>
                  <Heading level={2}>Tareas por fase</Heading>
                  {board.phases.map(phase => (
                    <VStack key={phase.id} gap={1}>
                      <HStack gap={2} vAlign="center"><StackItem><Text type="label" color="secondary">{phase.id}</Text></StackItem></HStack>
                      <List density="compact" hasDividers>
                        {phase.tasks.map(t => (
                          <ListItem
                            key={t.id}
                            label={t.title}
                            startContent={<StatusDot variant={t.complete ? 'success' : 'neutral'} label={t.complete ? 'completa' : 'abierta'} />}
                          />
                        ))}
                      </List>
                    </VStack>
                  ))}
                </VStack>
              )}
              {board.errors.length > 0 && (
                <VStack gap={2}>
                  <Heading level={2}>En riesgo</Heading>
                  <List density="compact" hasDividers>
                    {board.errors.map((e, i) => <ListItem key={i} label={e.reference} description={e.cause} startContent={<StatusDot variant="error" label="error" />} />)}
                  </List>
                </VStack>
              )}
            </VStack>
          );
        }}
      </Loading>
    </Page>
  );
}
