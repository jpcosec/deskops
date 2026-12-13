# Inventario de escrituras al Board y su fuente calculada

El Board (`desk/tasks/Board.md`, un `BoardDoc`) deja de ser un documento que
reescriben todos los verbos: la lista de tareas se calcula desde las tareas del
store (los `TaskDoc` bajo `desk/tasks/`), y el archivo queda con la definición
del board (título, scope, purpose, pills, rituales y fases). La fase de cada
tarea es el campo `phase` de su `TaskDoc`, editable con `deskops edit task`;
no hay comando de fases. Esta tabla es el mapa operación → fuente.

| Escritor (antes) | Dónde | Qué escribía en `Board.md` | Fuente calculada desde ahora |
|---|---|---|---|
| `add task` | `deskops/core/tasks.py` (`create_task_bundle` → `_append_task_to_board`) | Agregaba `desk/tasks/<id>.md` a `BoardDoc.tasks` | La existencia del `TaskDoc` en `desk/tasks/`: `doc_access.board_task_refs` |
| `edit task` (título/status/goal) | `deskops/core/doc_access.py` (`refresh_board` al guardar un campo de `_BOARD_TASK_FIELDS`) | Re-guardaba el Board para re-renderizar la composición `task_summaries` | Nada que escribir: la vista lee título/status/goal del `TaskDoc` vivo; la sección generada del archivo ya no se mantiene |
| `closeout commit` | `deskops/core/closure.py` (ruta de cierre) | Quitaba la tarea de `BoardDoc.tasks`, `git add desk/tasks/Board.md` y lo incluía en el commit de cierre; restauraba el archivo ante un fallo | El borrado del `TaskDoc` en el commit de cierre: al salir del store, sale del board calculado |
| `closeout supersede` | `deskops/core/closure.py` (ruta supersede) | Lo mismo que el cierre: quitar de `tasks`, stagear e incluir el Board en el commit | El borrado/destrackeo del `TaskDoc` superseded |
| `retire` | `deskops/core/retire.py` | `rewrite_referrers` quitaba referencias declaradas (p. ej. una pill) del Board; las balas del drawer al retirar una issue cerrada | Las referencias declaradas siguen siendo campos del `BoardDoc` (pills/rituales son definición del board y se editan ahí); la lista de tareas ya no es un campo que mantener porque sale del store |
| `drawer remove` / retirar plan | `deskops/core/drawer.py` | Quitaba las balas `- \`<stem>\`` del Board del drawer (`desk/drawer/tasks/Board.md`) | Ese archivo no es un `BoardDoc`: es el índice en prosa del drawer, y sus balas son su contenido; quitar la bala al borrar la entrada sigue siendo la operación (la vista `drawer` se calcula del store) |
| scaffold (`deskops init`) | plantilla `BoardDoc.__template__` | Escribía el Board semilla con `tasks: []` | Sin cambio: el archivo semilla define el board; su lista de tareas nace vacía y ya no crece |

Lectores que pasan a la fuente calculada (sin cambiar la forma de su salida):

- `deskops view board` (`_board_task_rows`, `on_board`): filas del store en el
  orden de la lista calculada.
- `deskops next` (`next_action_report`, `_next_task_path`): las rutas calculadas.
- `deskops list tasks --include-repos` (`list_repo_task_routes`): las rutas
  calculadas de cada repo registrado.
- Las compuertas de cierre (`_board_routes` en `closure.py`): una tarea está
  ruteada si su `TaskDoc` vive bajo `desk/tasks/`; ya no depende de que el
  Board la liste. (Qué compuertas corren es decisión del workflow, no de esta
  tabla.)
- `queue` e `integrate`: la fase de una tarea es su campo `phase`; las
  fases declaradas a la vieja usanza (`Phase.tasks` en el Board) se siguen
  leyendo como compatibilidad.

En el historial de git, cada commit `closeout:` toca `desk/tasks/Board.md`
junto a la tarea que cierra (verbi gratia `git log --oneline -- desk/tasks/Board.md`):
dos sesiones que crean tareas distintas hoy chocan en ese archivo. Con la
lista calculada, crear una tarea solo escribe su propio `TaskDoc`.
