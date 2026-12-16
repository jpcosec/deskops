// Comentarios de una tarea (CommentDoc): seleccionar un trozo del texto y comentarlo, o comentar la
// tarea entera; la lista muestra autor, fecha y estado, y cada comentario abierto se puede resolver.
// Patrón de plannotator: seleccionar texto -> comentar -> lista de anotaciones.
import {useState} from 'react';
import {Card} from '@astryxdesign/core/Card';
import {HStack, VStack} from '@astryxdesign/core/Stack';
import {Text} from '@astryxdesign/core/Text';
import {Badge} from '@astryxdesign/core/Badge';
import {Button} from '@astryxdesign/core/Button';
import {Dialog} from '@astryxdesign/core/Dialog';
import {TextInput} from '@astryxdesign/core/TextInput';
import {TextArea} from '@astryxdesign/core/TextArea';
import {COMMENT_PATHS, FIELD_LABEL, WHO_KEY, commentBody, formatActionError, openComments, postPath, quoteLine, resolveBody, commentListPath} from '../actions';
import {postJson, useApi, type TaskComment} from '../api';
import {Section} from './shared';

export type Anchor = {quote: string; field: string};

/** El trozo del texto de la tarea que hay seleccionado y el campo del que viene (null si no hay). */
export function currentSelection(): Anchor | null {
  const selection = window.getSelection();
  if (!selection || selection.isCollapsed || selection.rangeCount === 0) return null;
  const quote = selection.toString().trim();
  const node = selection.anchorNode;
  const holder = (node instanceof Element ? node : node?.parentElement)?.closest('[data-field]');
  return quote && holder ? {quote, field: holder.getAttribute('data-field') ?? ''} : null;
}

function CommentDialog({anchor, isOpen, onCancel, onOk}: {anchor: Anchor | null; isOpen: boolean; onCancel: () => void; onOk: (author: string, body: string) => void}) {
  const [author, setAuthor] = useState(() => localStorage.getItem(WHO_KEY) ?? '');
  const [body, setBody] = useState('');
  return (
    <Dialog isOpen={isOpen} onOpenChange={(v: boolean) => { if (!v) onCancel(); }} width={500}>
      <VStack gap={3} padding={2}>
        <Text weight="semibold">{anchor ? 'Comentar la selección' : 'Comentar la tarea'}</Text>
        {anchor && (
          <Card variant="muted" padding={3}>
            <VStack gap={1}>
              {anchor.field && <Text size="sm" color="secondary">{FIELD_LABEL[anchor.field] ?? anchor.field}</Text>}
              <Text size="sm" style={{fontStyle: 'italic'}}>“{quoteLine(anchor.quote, 400)}”</Text>
            </VStack>
          </Card>
        )}
        <TextInput label="Tu nombre" value={author} onChange={setAuthor} />
        <TextArea label="Comentario" rows={4} value={body} onChange={setBody} />
        <HStack gap={2}>
          <span style={{flex: 1}} />
          <Button label="Cancelar" variant="secondary" onClick={onCancel} />
          <Button
            label="Comentar"
            isDisabled={!author.trim() || !body.trim()}
            onClick={() => { localStorage.setItem(WHO_KEY, author.trim()); onOk(author, body); setBody(''); }}
          />
        </HStack>
      </VStack>
    </Dialog>
  );
}

export function CommentsPanel({taskId, desk, refreshKey, selection, onClearSelection}: {taskId: string; desk?: string; refreshKey: number; selection: Anchor | null; onClearSelection: () => void}) {
  const state = useApi<{comments: TaskComment[]}>(commentListPath(taskId, desk, refreshKey));
  const [dialog, setDialog] = useState<{anchor: Anchor | null} | null>(null);
  const [error, setError] = useState<string | null>(null);
  const comments = state.data?.comments ?? [];

  const add = async (author: string, body: string) => {
    const anchor = dialog?.anchor ?? null;
    setDialog(null);
    const {status, body: reply} = await postJson(postPath(COMMENT_PATHS.add, desk), commentBody(taskId, body, author, anchor));
    if (status === 200) { setError(null); onClearSelection(); state.reload(); } else setError(formatActionError(status, reply));
  };
  const resolve = async (comment: TaskComment) => {
    const {status, body} = await postJson(postPath(COMMENT_PATHS.resolve, desk), resolveBody(comment, localStorage.getItem(WHO_KEY) ?? ''));
    if (status === 200 || status === 409) { setError(status === 409 ? formatActionError(status, body) : null); state.reload(); } else setError(formatActionError(status, body));
  };

  return (
    <Section title={`Comentarios · ${openComments(comments)} abiertos de ${comments.length}`}>
      <VStack gap={2}>
        {selection ? (
          <Card variant="muted" padding={3}>
            <VStack gap={2}>
              <Text size="sm" style={{fontStyle: 'italic'}}>“{quoteLine(selection.quote)}”</Text>
              <Button size="sm" label="Comentar la selección" onClick={() => setDialog({anchor: selection})} />
            </VStack>
          </Card>
        ) : (
          <Text size="sm" color="secondary">Selecciona un trozo del texto para comentarlo, o comenta la tarea entera.</Text>
        )}
        <Button size="sm" variant="secondary" label="Comentar la tarea" onClick={() => setDialog({anchor: null})} />
        {error && <Text size="sm" color="secondary">{error}</Text>}
        {comments.map(comment => (
          <Card key={comment.id} padding={3} variant={comment.status === 'resolved' ? 'muted' : undefined}>
            <VStack gap={1}>
              <HStack gap={2} wrap="wrap" vAlign="center">
                <Text size="sm" weight="semibold">{comment.author}</Text>
                <Badge label={comment.status === 'open' ? 'abierto' : 'resuelto'} variant={comment.status === 'open' ? 'warning' : 'success'} />
                <Text size="sm" color="secondary">{comment.created_at.replace('T', ' ').replace('+00:00', ' UTC')}</Text>
              </HStack>
              {comment.quote && (
                <Text size="sm" color="secondary" style={{borderLeft: '3px solid currentColor', paddingLeft: 8, fontStyle: 'italic'}}>
                  {comment.field && `${FIELD_LABEL[comment.field] ?? comment.field}: `}“{quoteLine(comment.quote)}”
                </Text>
              )}
              <Text size="sm" style={{whiteSpace: 'pre-wrap'}}>{comment.body}</Text>
              {comment.status === 'resolved' ? (
                <Text size="sm" color="secondary">Resuelto por {comment.resolved_by}</Text>
              ) : (
                <HStack><Button size="sm" variant="secondary" label="Resolver" onClick={() => void resolve(comment)} /></HStack>
              )}
            </VStack>
          </Card>
        ))}
      </VStack>
      <CommentDialog key={dialog ? 'open' : 'closed'} anchor={dialog?.anchor ?? null} isOpen={dialog !== null} onCancel={() => setDialog(null)} onOk={(a, b) => void add(a, b)} />
    </Section>
  );
}
