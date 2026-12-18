# MIGRATE: deskops reescrito sobre sldb

El paquete viejo (`deskops/core`, `deskops/ops`, `deskops/runtime`, `deskops/surfaces/cli/commands`)
se borró. `deskops` es ahora el paquete nuevo, de ~8.600 líneas, construido sobre `sldb.api`:
los 25 modelos (con `CommentDoc`), las reglas, el ciclo de vida y las vistas son datos; el CLI y el MCP se generan
de una sola declaración de operaciones.

| Antes | Ahora |
|---|---|
| `deskops.core.models:<Doc>` en `.sldb/store.yaml` | `deskops.models:<Doc>` |
| `path: deskops/core/models/...` | `path: deskops/models/...` |
| `deskops.doc_access`, `deskops.paths`, `deskops.lifecycle` | `deskops.documents`, `deskops.desk`, datos en `desk/lifecycle/` |
| `deskops.cli.*`, `deskops.mcp_extension:register` | `deskops.surfaces.cli:main`, `deskops.surfaces.mcp:main` |
| `deskops.services.*`, `deskops.operations.DeskopsOperations` | `deskops.operations.<familia>` (funciones) |
| `deskops.models:FAQDoc` | `DeskFAQDoc`; reconstruir store si aparece el viejo |

El entry point de consola sigue siendo `deskops`; el plugin de sldb pasa a
`deskops.models.registry:PLUGIN`. El paquete nuevo se instala como el viejo
(`pip install -e .` / reinstalar distribución) y el MCP se sirve con
`python -m deskops.surfaces.mcp`.

## Qué tiene que hacer un repo consumidor

1. Si su `.sldb/store.yaml` o el `~/.sldb` global declaran la forma intermedia
   `deskops.core.models`, volver a `deskops.models` y `path: deskops/models/`:

```bash
sed -i 's|deskops\.core\.models:|deskops.models:|g; s|path: deskops/core/models/|path: deskops/models/|g' .sldb/store.yaml
# y lo mismo en ~/.sldb/store.yaml si lo migró antes
sldb stores install-package deskops --store .sldb --apply
sldb stores build --store .sldb
deskops bootstrap
deskops doctor --root .
git commit -am "[skip ci] store: modelos deskops a deskops.models"
```

Si el store ya usa `deskops.models:` y `path: deskops/models/`, no hay nada que cambiar en el store.

2. Reinstalar el paquete en el entorno que use el CLI/MCP (`pip install -e <ruta-deskops>`).
   Después migrar el repo consumidor con su propia tarea.

## Comandos y responsabilidades que cambiaron

- **Vistas:** `deskops view board|task|drawer|inbox|agents` sale de `ViewDoc` en sldb;
  la UI ya no arma el tablero por su cuenta.
- **Despacho:** deskops solo escribe el run y lee su resultado (`dispatch prepare`,
  `dispatch start`, `dispatch status`). Lanzar, supervisar, cosechar e integrar pasan a
  scion y paseo; los comandos viejos de orquestación (`dispatch reap`, `dispatch harvest`,
  `integrate`, cola) no existen. Ver `docs/reconstruccion/integraciones.md`.
- **Operaciones quitadas por no tener uso medido en el ecosistema:** `atoms crossroad`,
  `atoms proto`, `atoms tree`, `atoms type`, `atoms split`, `issue list`, `issue close`,
  `repo remove` y `message wake`. Sus documentos se conservan como datos; las demos o
  scripts que las llamaban se retiran o se reemplazan por `deskops atoms create/merge/delete`,
  `deskops drawer remove`, `deskops message ack/send` y `deskops repo register/whoami`.
- **Mantenimiento:** `deskops doctor` (y su alias `status`) detecta y repara estructura y
  documentos; `deskops desk install` deja solo las carpetas mínimas de `desk/` sin crear
  store; `deskops bootstrap` instala/registra sldb y los modelos del desk.
- **Alias deprecados:** los que quedan (`status`, `atoms list/show`) se conservan solo si
  la aceptación los cubre; el resto de los alias viejos desapareció.

## Modelo FAQ viejo

Si un store declara `FAQDoc` con `model_ref deskops.models:FAQDoc`, `desk update` avisa y
hay que reconstruir:

```bash
sldb stores build --store .sldb
```

## Instalaciones como herramienta (uv tool)

deskops depende de `specir`, que no está en PyPI: se toma del checkout hermano `../specir`
(`[tool.uv.sources]` en `pyproject.toml`). Una instalación editable hecha antes del corte no
recoge las dependencias nuevas (`cyclopts`, `specir`) y falla con `ModuleNotFoundError`.
Reinstalar con los tres checkouts hermanos, con sldb al día con su main:

```bash
cd <carpeta con deskops, sldb y specir>
uv tool install --reinstall --editable ./deskops --with-editable ./sldb --with-editable ./specir
deskops --help
```

## Tipos de tarea declarados (C4b, 2026-12-18)

Los siete tipos de tarea (`TaskCodeDoc`, `TaskDocsDoc`, `TaskDebugDoc`, `TaskRefactorDoc`,
`TaskDecisionDoc`, `TaskAggregateDoc`, `TaskExternalDoc`) ya no son clases de `deskops.models`:
son modelos declarados (`deskops/data/task_types.yaml`, `declared_models` del paquete) que sldb
genera en `sldb_generated/` del proyecto del store. Un store que los tenía registrados como
`deskops.models:TaskCodeDoc` apunta a una clase que ya no existe hasta que se migra.

Requiere sldb main desde 064a7fbca (repoint de modelos que pasan a `declared_models`). Por repo,
desde su raíz:

1. Ponerse al día con la rama de integración y con deskops y sldb instalados en su última main.
2. `deskops init .` reinstala el paquete: genera los siete tipos y cambia su `model_ref` en
   `.sldb/store.yaml` sin tocar los documentos (sldb lo informa como "models repointed").
3. `sldb stores check --store .sldb`: no debe aparecer `store/model-unresolved` para un `Task*Doc`.
4. `git add .sldb/store.yaml sldb_generated/` (nunca `git add -A`) y commit con `[skip ci]`.

`sldb_generated/` va en git: es el código de los modelos que el store registra.

Un desk agrega un tipo propio sin Python, por ejemplo una tarea de UI con un campo `screen`:
`sldb.api.create_model(store, {"name": "TaskUiDoc", "base": "TaskDoc", "example": {"status": "draft"},
"fields": [{"name": "task_type", "type": "str", "enum": ["task.ui"], "default": "task.ui", ...},
{"name": "screen", "type": "str", "default": "", ...}]})`. `deskops add task --task-type task.ui`
lo usa, y la pantalla Tarea de la UI muestra y edita `screen` sola (C8, `deskops schema`).

Las vistas del paquete (agents, board, drawer, inbox, task) se siembran en `desk/views/`, no en la
raíz del repo. Si un `deskops init` anterior dejó `views/` en la raíz: `sldb docs untrack views/<v>.md
--store .sldb` por cada una, borra `views/` y vuelve a correr `deskops init .`.

Con sldb main desde 45dfbd303, `sldb stores build` re-apunta solo un modelo cuyo `model_ref`
cambió en store.yaml. Con un sldb anterior el índice derivado sigue en `deskops.models:Task*Doc`
(síntoma: `'task.code' is not a registered task type`), y hay que reconstruirlo desde cero:
`mv .sldb/core /tmp/core-viejo && sldb stores build --store .sldb`.

## `PRDoc` pasa a deskops (2026-12-18)

deskops es dueño del documento de PR (`deskops.models:PRDoc`, `desk/PRS/pr-<N>.md`) y trae
`deskops pr check --pr <N>` para el CI: falla si falta el documento, si no valida, si `change`,
`testing` o `pending` están vacíos, o si un origen `task-…` no es ni fue una tarea de `desk/tasks`.
Los campos son los del modelo local de MEPU (`desk/models/pr_doc.py`), así que sus documentos validan
sin cambios. Un repo con su propio `PRDoc`:

1. Se pone al día con su rama de integración y actualiza deskops.
2. Deja de trackear los documentos que el modelo local trackea (`sldb docs untrack desk/PRS/pr-<N>.md --store .sldb`;
   `sldb models remove` falla mientras trackee alguno), borra el modelo con `sldb models remove PRDoc --store .sldb`
   y, si su store enlaza a deskops, `sldb models inherit deskops:PRDoc --store .sldb`.
3. Corre `deskops init .`: registra o hereda `PRDoc` e incluye `desk/PRS/pr-*.md`.
4. Borra `desk/models/pr_doc.py` y la mención en su AGENTS.md.
5. `deskops pr check --pr <N>` sobre un PR existente; en CI, el mismo comando con el número del PR.
6. Commit de `.sldb/store.yaml`, AGENTS.md y el borrado, con `[skip ci]`.

## `ArtifactDoc`: los artefactos generados se registran en el desk (2026-12-18)

deskops trae `deskops.models:ArtifactDoc` (`desk/artifacts/artifact-<slug>.md`) para registrar un
informe, diagnóstico o propuesta que genera Claude o el desk: ruta, productor, sesión, fuentes,
consumidores, última corrida y comando para regenerarlo. Un repo consumidor no tiene que hacer
nada: `deskops init .` (o el primer `deskops add artifact`) registra el modelo en su store, y
`deskops doctor` empieza a avisar por los artefactos registrados que no tienen consumidores, que
nunca corrieron o cuyo archivo no existe. Un repo con artefactos sin registrar no recibe avisos
por ellos: registrarlos es `deskops add artifact <ruta> --title ... --producer ... --consumer ...`.
