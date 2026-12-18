// C8: los campos propios del tipo de una tarea, leídos de GET /api/schema?task=<id>.
// La UI no nombra ningún tipo: un tipo declarado nuevo (p. ej. task.ui con `screen`) sale solo.

export type SchemaField = {name: string; type: string; description: string; enum: unknown[]; default: unknown; value?: unknown};
export type TaskSchema = {task_type: string; model: string; fields: SchemaField[]};
export type FieldRow = {name: string; label: string; help: string; value: string; editor: 'select' | 'text' | 'list'; options: string[]};

export const schemaPath = (task: string): string => `/api/schema?task=${encodeURIComponent(task)}`;
export const EDIT_PATH = '/api/edit';

function shown(value: unknown, list: boolean): string {
  if (value === null || value === undefined) return '';
  if (list) return Array.isArray(value) ? value.map(String).join('\n') : String(value);
  return String(value);
}

/** Una fila por campo propio del tipo, con el editor que le toca según su esquema. */
export function fieldRows(schema: TaskSchema | undefined): FieldRow[] {
  return (schema?.fields ?? []).map(field => {
    const list = field.type === 'array';
    const options = (field.enum ?? []).map(String);
    return {
      name: field.name,
      label: field.name.replace(/_/g, ' '),
      help: field.description,
      value: shown(field.value ?? field.default, list),
      editor: options.length ? 'select' : list ? 'list' : 'text',
      options,
    };
  });
}

/** El cuerpo de POST /api/edit para guardar un campo: una lista va como JSON, una línea por ítem. */
export function editBody(task: string, row: FieldRow, text: string): {subject: string; selector: string; field: string; value: string} {
  const value = row.editor === 'list' ? JSON.stringify(text.split('\n').map(s => s.trim()).filter(Boolean)) : text;
  return {subject: 'task', selector: task, field: row.name, value};
}
