// Pantalla Inbox: notas de GET /api/view?vista=inbox y las escrituras que serve.py
// delega a deskops2 — Reconocer (POST /api/message/ack) y Pasar al drawer
// (POST /api/promote/inbox-to-drawer-task), ambas con guarda version (sha256 de la nota).
import {useState} from 'react';
import {HStack, VStack} from '@astryxdesign/core/Layout';
import {Heading, Text} from '@astryxdesign/core/Text';
import {Badge} from '@astryxdesign/core/Badge';
import {Button} from '@astryxdesign/core/Button';
import {Divider} from '@astryxdesign/core/Divider';
import {Link} from '@astryxdesign/core/Link';
import {Table, pixel, type TableColumn} from '@astryxdesign/core/Table';
import {Timestamp} from '@astryxdesign/core/Timestamp';
import {Token} from '@astryxdesign/core/Token';
import {SegmentedControl, SegmentedControlItem} from '@astryxdesign/core/SegmentedControl';
import {postJson, useView, type Note} from '../api';
import {INBOX_PATHS, canAck, canPromote, filterNotes, formatActionError, inboxBody, inboxConfirmBody, noteRoute, postPath, viewSuffix, type InboxFilter} from '../actions';
import {ActionStatus, ConfirmDialog, Loading, Prose, SplitPage} from './shared';
import type {ScreenProps} from './Board';

type Status = {kind: 'pending' | 'ok' | 'error'; message: string} | null;
type Action = 'ack' | 'promote';

export function InboxView({desk, refreshKey, onWritten}: ScreenProps & {onWritten?: () => void}) {
  const state = useView<{notes: Note[]; count: number; open: number}>(viewSuffix('inbox', {desk, refresh: refreshKey}));
  const [filter, setFilter] = useState<InboxFilter>('all');
  const [selected, setSelected] = useState<string | null>(null);
  const [status, setStatus] = useState<Status>(null);
  const [confirming, setConfirming] = useState<Action | null>(null);

  const act = async (action: Action, note: Note) => {
    setConfirming(null);
    setStatus({kind: 'pending', message: action === 'ack' ? 'Reconociendo…' : 'Pasando al drawer…'});
    const {status: code, body} = await postJson(postPath(INBOX_PATHS[action], desk), inboxBody(note.id, note.revision ?? ''));
    if (code === 200) {
      const output = (body as {path?: string} | null)?.path ?? '';
      setStatus({
        kind: 'ok',
        message: action === 'ack' ? 'Nota reconocida con deskops message ack.' : `Pasada al drawer con deskops promote inbox-to-drawer-task. ${output}`.trim(),
      });
      state.reload();
      onWritten?.();
      return;
    }
    setStatus({kind: 'error', message: formatActionError(code, body)});
  };

  return (
    <Loading state={state}>
      {inbox => {
        const notes = filterNotes(inbox.notes, filter);
        const note = inbox.notes.find(n => n.id === selected);
        const columns: TableColumn<Note>[] = [
          {
            key: 'title',
            header: 'Nota',
            renderCell: (n: Note) => (
              <VStack gap={0.5}>
                <Link href="#" onClick={(e: {preventDefault?: () => void}) => { e?.preventDefault?.(); setSelected(n.id); setStatus(null); }}>
                  <Text type="body" weight={n.id === selected ? 'bold' : n.acknowledged ? 'normal' : 'semibold'}>{n.title}</Text>
                </Link>
                <Text type="supporting" color="secondary">{noteRoute(n)}</Text>
              </VStack>
            ),
          },
          {key: 'kind', header: 'Tipo', width: pixel(120), renderCell: (n: Note) => <Token size="sm" label={n.kind} color={n.acknowledged ? 'gray' : 'yellow'} />},
          {key: 'date', header: 'Fecha', width: pixel(120), renderCell: (n: Note) => <Timestamp value={n.date} format="date" color="secondary" />},
        ];
        return (
          <SplitPage
            title="Inbox"
            hint={`${inbox.open} abiertas de ${inbox.count} · notas entrantes de otros repos`}
            actions={
              <SegmentedControl value={filter} onChange={(v: string) => setFilter(v as InboxFilter)} label="Notas" size="sm">
                <SegmentedControlItem value="all" label="Todas" />
                <SegmentedControlItem value="open" label="Sin reconocer" />
                <SegmentedControlItem value="acked" label="Reconocidas" />
              </SegmentedControl>
            }
            selectedId={note?.id ?? null}
            onClose={() => setSelected(null)}
            inspectorLabel="Nota"
            emptyTitle="Ninguna nota abierta"
            emptyDescription="Elige una nota de la tabla para leerla."
            inspector={
              note ? (
                <>
                  <VStack gap={2}>
                    <Heading level={2}>{note.title}</Heading>
                    <HStack gap={2} wrap="wrap">
                      <Badge label={note.kind} variant="neutral" />
                      <Text type="supporting" color="secondary">{noteRoute(note)} · {note.status}</Text>
                    </HStack>
                  </VStack>
                  <HStack gap={2}>
                    <Button label="Pasar al drawer" size="sm" isDisabled={!canPromote(note) || status?.kind === 'pending'} onClick={() => setConfirming('promote')} />
                    <Button label="Reconocer" size="sm" variant="secondary" isDisabled={!canAck(note) || status?.kind === 'pending'} onClick={() => setConfirming('ack')} />
                  </HStack>
                  <ActionStatus status={status} />
                  <Divider />
                  <Prose text={note.body} />
                  {note.acknowledged && (
                    <Text type="supporting" color="secondary">
                      Ya reconocida{note.acknowledged_by ? ` por ${note.acknowledged_by}` : ''}{note.acknowledged_at ? ` el ${note.acknowledged_at}` : ''}.
                    </Text>
                  )}
                  {confirming && (
                    <ConfirmDialog
                      open
                      title={confirming === 'ack' ? 'Reconocer mensaje' : 'Pasar al drawer'}
                      body={inboxConfirmBody(confirming, note)}
                      okLabel={confirming === 'ack' ? 'Reconocer' : 'Pasar al drawer'}
                      onCancel={() => setConfirming(null)}
                      onOk={() => void act(confirming, note)}
                    />
                  )}
                </>
              ) : null
            }>
            <Table data={notes} columns={columns} idKey="id" density="balanced" dividers="rows" hasHover textOverflow="wrap" />
          </SplitPage>
        );
      }}
    </Loading>
  );
}
