// Pantalla Revisión: recibos de la tarea seleccionada (task.receipts de la vista task).
import {VStack} from '@astryxdesign/core/Layout';
import {Heading, Text} from '@astryxdesign/core/Text';
import {EmptyState} from '@astryxdesign/core/EmptyState';
import {Table, pixel, type TableColumn} from '@astryxdesign/core/Table';
import {Timestamp} from '@astryxdesign/core/Timestamp';
import {Token} from '@astryxdesign/core/Token';
import {useView, type Receipt, type TaskView} from '../api';
import {receiptLine, viewSuffix} from '../actions';
import type {ScreenProps} from './Board';
import {Loading, Page} from './shared';

const columns: TableColumn<Receipt>[] = [
  {key: 'kind', header: 'Tipo', width: pixel(140), renderCell: (r: Receipt) => <Token size="sm" label={r.kind} />},
  {
    key: 'verdict',
    header: 'Veredicto',
    width: pixel(140),
    renderCell: (r: Receipt) => <Token size="sm" label={r.verdict} color={r.verdict === 'accepted' ? 'green' : r.verdict === 'rejected' ? 'red' : 'gray'} />,
  },
  {key: 'anchor', header: 'Ancla', width: pixel(120), renderCell: (r: Receipt) => <Token size="sm" label={r.anchor_state} color={r.anchor_state === 'intact' ? 'gray' : 'yellow'} />},
  {key: 'created', header: 'Creado', width: pixel(160), renderCell: (r: Receipt) => <Timestamp value={r.created_at} format="date_time" color="secondary" />},
  {key: 'line', header: 'Recibo', renderCell: (r: Receipt) => <Text type="supporting" style={{fontFamily: 'monospace', wordBreak: 'break-all'}}>{receiptLine(r)}</Text>},
];

export function RevisionView({taskId, desk, refreshKey}: {taskId: string | null} & ScreenProps) {
  const state = useView<TaskView>(taskId ? viewSuffix('task', {desk, id: taskId, refresh: refreshKey}) : null);
  return (
    <Page title="Revisión" hint="Recibos de revisión de la tarea seleccionada (ReviewDoc)">
      {!taskId ? (
        <EmptyState isCompact title="Ninguna tarea elegida" description="Elige una tarea en el Board." />
      ) : (
        <Loading state={state}>
          {view => (
            <VStack gap={4}>
              <Heading level={2}>{view.task.title}</Heading>
              <Table
                data={view.task.receipts}
                columns={columns}
                idKey="id"
                density="balanced"
                dividers="rows"
                emptyState={<EmptyState isCompact title="Sin recibos" description="Esta tarea aún no tiene recibos de revisión." />}
              />
            </VStack>
          )}
        </Loading>
      )}
    </Page>
  );
}
