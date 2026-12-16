// Apuntar: nota rápida al inbox del desk (message send, kind suggestion). El inbox ya es la entrada
// de lo que aún no es trabajo; de ahí se reconoce o se pasa al drawer (promote) cuando haya que hacerlo.
import {useState} from 'react';
import {HStack, VStack} from '@astryxdesign/core/Stack';
import {Text} from '@astryxdesign/core/Text';
import {Button} from '@astryxdesign/core/Button';
import {Dialog} from '@astryxdesign/core/Dialog';
import {TextInput} from '@astryxdesign/core/TextInput';
import {TextArea} from '@astryxdesign/core/TextArea';
import {NOTE_PATH, WHO_KEY, formatActionError, noteSendBody, postPath} from '../actions';
import {postJson} from '../api';

export function ApuntarDialog({isOpen, desk, onClose, onWritten}: {isOpen: boolean; desk?: string; onClose: () => void; onWritten: () => void}) {
  const [title, setTitle] = useState('');
  const [text, setText] = useState('');
  const [author, setAuthor] = useState(() => localStorage.getItem(WHO_KEY) ?? '');
  const [message, setMessage] = useState<string | null>(null);
  const [sending, setSending] = useState(false);

  const send = async () => {
    setSending(true);
    const {status, body} = await postJson(postPath(NOTE_PATH, desk), noteSendBody(title, text, author));
    setSending(false);
    if (status !== 200) return setMessage(formatActionError(status, body));
    localStorage.setItem(WHO_KEY, author.trim());
    setTitle(''); setText(''); setMessage(null);
    onWritten();
    onClose();
  };

  return (
    <Dialog isOpen={isOpen} onOpenChange={(v: boolean) => { if (!v) onClose(); }} width={500}>
      <VStack gap={3} padding={2}>
        <Text weight="semibold">Apuntar</Text>
        <Text size="sm" color="secondary">Queda como nota en el inbox del desk; de ahí se reconoce o se pasa al drawer.</Text>
        <TextInput label="Título (opcional)" value={title} onChange={setTitle} />
        <TextArea label="Qué quieres apuntar" rows={4} value={text} onChange={setText} />
        <TextInput label="Tu nombre" value={author} onChange={setAuthor} />
        {message && <Text size="sm" color="secondary">{message}</Text>}
        <HStack gap={2}>
          <span style={{flex: 1}} />
          <Button label="Cancelar" variant="secondary" onClick={onClose} />
          <Button label={sending ? 'Apuntando…' : 'Apuntar'} isDisabled={!text.trim() || !author.trim() || sending} onClick={() => void send()} />
        </HStack>
      </VStack>
    </Dialog>
  );
}
