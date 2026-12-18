import {describe, expect, it} from 'vitest';
import {editBody, fieldRows, schemaPath, type TaskSchema} from '../src/esquema';

// Un tipo que no existe en el código de deskops ni de la UI: solo vive en esta fixture.
const FIXTURE: TaskSchema = {
  task_type: 'task.ui-fixture',
  model: 'TaskUiFixtureDoc',
  fields: [
    {name: 'screen', type: 'string', description: 'The screen it changes.', enum: [], default: '', value: 'Board'},
    {name: 'viewport', type: 'string', description: 'Where it is checked.', enum: ['desktop', 'mobile'], default: 'desktop'},
    {name: 'components', type: 'array', description: 'Astryx components it uses.', enum: [], default: [], value: ['Card', 'Token']},
  ],
};

describe('campos propios de un tipo declarado', () => {
  it('salen todos, con su editor, sin código del tipo', () => {
    const rows = fieldRows(FIXTURE);
    expect(rows.map(r => r.name)).toEqual(['screen', 'viewport', 'components']);
    expect(rows.map(r => r.editor)).toEqual(['text', 'select', 'list']);
    expect(rows[0].value).toBe('Board');
    expect(rows[1]).toMatchObject({value: 'desktop', options: ['desktop', 'mobile']});
    expect(rows[2].value).toBe('Card\nToken');
  });

  it('guardar arma la edición de un campo, y una lista va como JSON', () => {
    const rows = fieldRows(FIXTURE);
    expect(editBody('task-x', rows[0], 'Inbox')).toEqual({subject: 'task', selector: 'task-x', field: 'screen', value: 'Inbox'});
    expect(editBody('task-x', rows[2], 'Card\n\nBadge ').value).toBe('["Card","Badge"]');
  });

  it('un tipo sin campos propios no muestra nada', () => {
    expect(fieldRows({task_type: 'task.code', model: 'TaskCodeDoc', fields: []})).toEqual([]);
    expect(fieldRows(undefined)).toEqual([]);
    expect(schemaPath('task a')).toBe('/api/schema?task=task%20a');
  });
});
