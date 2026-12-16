// Comentarios de una tarea (CommentDoc): seleccionar un trozo del texto y comentarlo, o comentar la tarea entera.
// Dos piezas de Astryx: el pin en el margen de cada campo (CommentPinInMargin: un CommentPin con el hilo en un popover)
// y la lista "Comentarios y actividad" de la plantilla work-item-detail (avatar, autor, fecha y el cuerpo en una Card muted).
import {useState, type ReactNode} from 'react';
import {Card} from '@astryxdesign/core/Card';
import {Avatar} from '@astryxdesign/core/Avatar';
import {CommentPin} from '@astryxdesign/core/CommentPin';
import {usePopover} from '@astryxdesign/core/Popover';
import {HStack, StackItem, VStack} from '@astryxdesign/core/Layout';
import {Heading, Text} from '@astryxdesign/core/Text';
import {Badge} from '@astryxdesign/core/Badge';
import {Button} from '@astryxdesign/core/Button';
import {Timestamp} from '@astryxdesign/core/Timestamp';
import {Dialog, DialogHeader} from '@astryxdesign/core/Dialog';
import {Layout, LayoutContent, LayoutFooter} from '@astryxdesign/core/Layout';
import {TextInput} from '@astryxdesign/core/TextInput';
import {TextArea} from '@astryxdesign/core/TextArea';
import {COMMENT_PATHS, FIELD_LABEL, WHO_KEY, commentBody, formatActionError, openComments, postPath, quoteLine, resolveBody, commentListPath} from '../actions';
import {postJson, useApi, type TaskComment} from '../api';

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

export type Comments = {
  list: TaskComment[];
  error: string | null;
  resolve: (comment: TaskComment) => Promise<void>;
  add: (anchor: Anchor | null, author: string, body: string) => Promise<void>;
};

/** Los comentarios de una tarea y sus dos escrituras (comentar, resolver); una sola fuente para pins y lista. */
export function useComments(taskId: string, desk: string | undefined, refreshKey: number, onAdded: () => void): Comments {
  const state = useApi<{comments: TaskComment[]}>(commentListPath(taskId, desk, refreshKey));
  const [error, setError] = useState<string | null>(null);
  const add = async (anchor: Anchor | null, author: string, body: string) => {
    const {status, body: reply} = await postJson(postPath(COMMENT_PATHS.add, desk), commentBody(taskId, body, author, anchor));
    if (status === 200) { setError(null); onAdded(); state.reload(); } else setError(formatActionError(status, reply));
  };
  const resolve = async (comment: TaskComment) => {
    const {status, body} = await postJson(postPath(COMMENT_PATHS.resolve, desk), resolveBody(comment, localStorage.getItem(WHO_KEY) ?? ''));
    if (status === 200 || status === 409) { setError(status === 409 ? formatActionError(status, body) : null); state.reload(); } else setError(formatActionError(status, body));
  };
  return {list: state.data?.comments ?? [], error, resolve, add};
}

function when(comment: TaskComment): string {
  return comment.created_at.replace('T', ' ').replace('+00:00', ' UTC');
}

function QuoteLine({comment}: {comment: TaskComment}) {
  return comment.quote ? (
    <Text type="supporting" color="secondary">
      {comment.field && `${FIELD_LABEL[comment.field] ?? comment.field}: `}“{quoteLine(comment.quote)}”
    </Text>
  ) : null;
}

function MarginPin({comment, onResolve}: {comment: TaskComment; onResolve: (c: TaskComment) => void}) {
  const thread = usePopover({dialogLabel: `Comentario de ${comment.author}`});
  return (
    <>
      <CommentPin
        label={`Abrir el comentario de ${comment.author}`}
        participants={[{id: comment.author, name: comment.author}]}
        isHighlighted={thread.isOpen}
        ref={thread.triggerRef}
        onClick={thread.toggle}
        {...thread.triggerProps}
      />
      {thread.render(
        <Card width={300} padding={3} variant="transparent">
          <VStack gap={2}>
            <HStack gap={2} vAlign="center">
              <Text type="body" weight="bold">{comment.author}</Text>
              <Badge label={comment.status === 'open' ? 'abierto' : 'resuelto'} variant={comment.status === 'open' ? 'warning' : 'success'} />
            </HStack>
            <QuoteLine comment={comment} />
            <Text type="body">{comment.body}</Text>
            {comment.status === 'open' && <HStack><Button size="sm" variant="secondary" label="Resolver" onClick={() => onResolve(comment)} /></HStack>}
          </VStack>
        </Card>,
        {placement: 'below', alignment: 'end'},
      )}
    </>
  );
}

/** Un campo de la tarea con sus comentarios abiertos como pins en el margen derecho (CommentPinInMargin). */
export function FieldWithPins({field, comments, children}: {field: string; comments: Comments; children: ReactNode}) {
  const pins = comments.list.filter(c => c.field === field && c.status === 'open');
  return (
    <HStack gap={5} vAlign="start">
      <StackItem size="fill">{children}</StackItem>
      {pins.length > 0 && (
        <VStack gap={1}>
          {pins.map(c => <MarginPin key={c.id} comment={c} onResolve={comments.resolve} />)}
        </VStack>
      )}
    </HStack>
  );
}

function CommentDialog({anchor, isOpen, onCancel, onOk}: {anchor: Anchor | null; isOpen: boolean; onCancel: () => void; onOk: (author: string, body: string) => void}) {
  const [author, setAuthor] = useState(() => localStorage.getItem(WHO_KEY) ?? '');
  const [body, setBody] = useState('');
  return (
    <Dialog isOpen={isOpen} onOpenChange={(v: boolean) => { if (!v) onCancel(); }} purpose="form" width={500}>
      <Layout
        header={<DialogHeader title={anchor ? 'Comentar la selección' : 'Comentar la tarea'} onOpenChange={() => onCancel()} />}
        content={
          <LayoutContent>
            <VStack gap={4}>
              {anchor && (
                <Card variant="muted" padding={3}>
                  <VStack gap={1}>
                    {anchor.field && <Text type="supporting" color="secondary">{FIELD_LABEL[anchor.field] ?? anchor.field}</Text>}
                    <Text type="supporting">“{quoteLine(anchor.quote, 400)}”</Text>
                  </VStack>
                </Card>
              )}
              <TextInput label="Tu nombre" value={author} onChange={setAuthor} />
              <TextArea label="Comentario" rows={4} value={body} onChange={setBody} />
            </VStack>
          </LayoutContent>
        }
        footer={
          <LayoutFooter>
            <HStack gap={2} hAlign="end">
              <Button label="Cancelar" variant="secondary" onClick={onCancel} />
              <Button
                label="Comentar"
                variant="primary"
                isDisabled={!author.trim() || !body.trim()}
                onClick={() => { localStorage.setItem(WHO_KEY, author.trim()); onOk(author, body); setBody(''); }}
              />
            </HStack>
          </LayoutFooter>
        }
      />
    </Dialog>
  );
}

/** "Comentarios y actividad" de la plantilla work-item-detail, con la acción de comentar la selección o la tarea. */
export function CommentsPanel({comments, selection, onClearSelection}: {comments: Comments; selection: Anchor | null; onClearSelection: () => void}) {
  const [dialog, setDialog] = useState<{anchor: Anchor | null} | null>(null);
  const {list} = comments;
  return (
    <VStack gap={6}>
      <HStack gap={2} vAlign="center" hAlign="between" wrap="wrap">
        <Heading level={2}>Comentarios · {openComments(list)} abiertos de {list.length}</Heading>
        <HStack gap={2}>
          {selection && <Button label="Comentar la selección" onClick={() => setDialog({anchor: selection})} />}
          <Button label="Comentar la tarea" variant={selection ? 'secondary' : 'primary'} onClick={() => setDialog({anchor: null})} />
        </HStack>
      </HStack>
      {selection ? (
        <Card variant="muted" padding={3}><Text type="supporting">Selección: “{quoteLine(selection.quote)}”</Text></Card>
      ) : (
        <Text type="supporting" color="secondary">Selecciona un trozo del texto para comentarlo, o comenta la tarea entera.</Text>
      )}
      {comments.error && <Text type="supporting" color="secondary" role="alert">{comments.error}</Text>}
      {list.map(comment => (
        <HStack key={comment.id} gap={3} vAlign="start">
          <Avatar name={comment.author} size="sm" />
          <StackItem size="fill">
            <VStack gap={1}>
              <HStack gap={2} vAlign="center">
                <Text type="body" weight="semibold">{comment.author}</Text>
                <Badge label={comment.status === 'open' ? 'abierto' : 'resuelto'} variant={comment.status === 'open' ? 'warning' : 'success'} />
                <StackItem size="fill" />
                <Timestamp value={comment.created_at} format="relative" type="supporting" color="secondary" />
              </HStack>
              <Card variant={comment.status === 'resolved' ? 'transparent' : 'muted'} padding={3}>
                <VStack gap={1}>
                  <QuoteLine comment={comment} />
                  <Text type="body" style={{whiteSpace: 'pre-wrap'}}>{comment.body}</Text>
                </VStack>
              </Card>
              {comment.status === 'resolved' ? (
                <Text type="supporting" color="secondary">Resuelto por {comment.resolved_by} · {when(comment)}</Text>
              ) : (
                <HStack><Button size="sm" variant="ghost" label="Resolver" onClick={() => void comments.resolve(comment)} /></HStack>
              )}
            </VStack>
          </StackItem>
        </HStack>
      ))}
      <CommentDialog
        key={dialog ? 'open' : 'closed'}
        anchor={dialog?.anchor ?? null}
        isOpen={dialog !== null}
        onCancel={() => setDialog(null)}
        onOk={(a, b) => { const anchor = dialog?.anchor ?? null; setDialog(null); void comments.add(anchor, a, b).then(onClearSelection); }}
      />
    </VStack>
  );
}
