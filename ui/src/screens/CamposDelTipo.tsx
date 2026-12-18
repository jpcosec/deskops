// C8: los campos que el tipo de la tarea agrega sobre TaskDoc, leídos de su esquema
// (GET /api/schema?task=…) y editables con POST /api/edit. No nombra ningún tipo.
import {useState} from 'react';
import {VStack, HStack} from '@astryxdesign/core/Layout';
import {Heading, Text} from '@astryxdesign/core/Text';
import {Button} from '@astryxdesign/core/Button';
import {TextInput} from '@astryxdesign/core/TextInput';
import {TextArea} from '@astryxdesign/core/TextArea';
import {Selector} from '@astryxdesign/core/Selector';
import {postJson, useApi} from '../api';
import {EDIT_PATH, editBody, fieldRows, schemaPath, type FieldRow, type TaskSchema} from '../esquema';

function Campo({task, row, onSaved}: {task: string; row: FieldRow; onSaved: () => void}) {
  const [text, setText] = useState(row.value);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const save = async () => {
    setSaving(true);
    const res = await postJson(EDIT_PATH, editBody(task, row, text));
    setSaving(false);
    const body = res.body as {error?: {message?: string} | string} | null;
    if (res.status !== 200 || body?.error) setError(String((body?.error as {message?: string})?.message ?? body?.error ?? res.status));
    else {
      setError(null);
      onSaved();
    }
  };
  const editor =
    row.editor === 'select' ? (
      <Selector label={row.label} value={text} onChange={(v: string) => setText(v)} options={row.options.map(o => ({value: o, label: o}))} />
    ) : row.editor === 'list' ? (
      <TextArea label={`${row.label} (uno por línea)`} rows={3} value={text} onChange={setText} />
    ) : (
      <TextInput label={row.label} value={text} onChange={setText} />
    );
  return (
    <VStack gap={1}>
      {editor}
      {row.help ? <Text type="supporting" color="secondary">{row.help}</Text> : null}
      <HStack gap={2}>
        <Button size="sm" label="Guardar" isDisabled={saving || text === row.value} onClick={save} />
        {error ? <Text type="supporting" role="alert">{error}</Text> : null}
      </HStack>
    </VStack>
  );
}

export function CamposDelTipo({task}: {task: string}) {
  const schema = useApi<TaskSchema>(schemaPath(task));
  const rows = fieldRows(schema.data);
  if (!rows.length) return null;
  return (
    <VStack gap={4}>
      <Heading level={3}>Campos de {schema.data?.task_type}</Heading>
      {rows.map(row => <Campo key={`${row.name}:${row.value}`} task={task} row={row} onSaved={schema.reload} />)}
    </VStack>
  );
}
