---
atoms:
- id: atom-las-capas-de-deskops-son-nucleo-operacion-y-mantenimiento-y-uso-en-paquetes-separados
  role: documents
- id: atom-deskops-es-un-paquete-sobre-sldb-api-y-no-importa-internos-de-sldb
  role: documents
- id: atom-el-mcp-de-deskops-cubre-el-uso-diario-del-cli-y-deja-fuera-administracion-e-instalacion
  role: documents
- id: atom-cada-seccion-de-los-docs-de-deskops-cita-el-atomo-del-que-se-materializa
  role: documents
---
# Capas de deskops

Source atoms are declared in the YAML frontmatter.

Esta página explica, en una sola vista, en qué capa vive cada cosa de deskops: el núcleo (core), la operación y el mantenimiento (ops y operations) y el uso (surfaces y runtime). Es la página por capa que pide la tarea de documentación; el mapa detallado y fechado por módulo es `desk/drawer/plans/deskops-plugin-de-sldb/capas.md`, y la versión normativa de qué puede importar cada paquete son los contratos de import-linter de `pyproject.toml`.

## Las tres capas y los cinco paquetes

Átomo: `atom-las-capas-de-deskops-son-nucleo-operacion-y-mantenimiento-y-uso-en-paquetes-separados`

Las tres capas del diagnóstico son responsabilidades, y hoy viven en paquetes separados:

| Capa | Paquete(s) | Qué contiene |
| --- | --- | --- |
| Núcleo | `deskops/core/` | Modelos del workflow, ciclo de vida, reglas y compuertas de activación y cierre, documentos del desk (tareas, pills, ritos, átomos, recibos) y las vistas del núcleo (prompt de tarea, Board, `next`). Sin git, sin subprocesos, sin lanzadores de agentes y sin texto de ayuda. |
| Operación y mantenimiento | `deskops/ops/` | Que el desk esté sano y coherente con el código: `doctor`, `bootstrap` e `init`/scaffold, migraciones de desk y de store, registro de repositorios, chequeos de grafo y la selección de tests dirigidos. |
| Uso | `deskops/runtime/`, `deskops/operations/`, `deskops/surfaces/` | Lo que toca el mundo y lo que lo expone: runtime ejecuta git, scion/paseo, herdr, la cola y el dispatch; operations es la fachada con una operación por verbo; surfaces pone el CLI, el MCP y las vistas delante de operations. |

Fuera de las tres capas quedan dos paquetes con otro papel: `deskops/data/` guarda las semillas que el paquete instala en cada desk (grafo de ciclo de vida en `deskops/data/lifecycle/`, reglas en `deskops/data/rules/`, templates y vistas), y `deskops/testing/` es el harness público que otros repos usan para declarar suites en otro lenguaje (`deskops.testing.foreign_suites`).

## Núcleo: `deskops.core`

Átomo: `atom-las-capas-de-deskops-son-nucleo-operacion-y-mantenimiento-y-uso-en-paquetes-separados`

El núcleo es el modelo del workflow como dato de sldb: los tipos de tarea y sus compuertas son modelos y `RuleDoc`s, las transiciones son aristas del grafo del desk y la evidencia de cierre se verifica contra la regla del tipo. Sus piezas principales:

- `deskops/core/models/` — los modelos de documentos del desk (`TaskDoc` y tipos de tarea, `AtomDoc`, `PillDoc`, `RitualDoc`, `BoardDoc`, `ReviewDoc`, `RunDoc`, roles y perfiles de runtime, repositorios); cada modelo declara su vocabulario de esquema.
- `deskops/core/lifecycle.py` y `deskops/core/workflow/` — el grafo de ciclo de vida: nodos rito y aristas con condición y efectos (`sets`), y la vista de `next`.
- `deskops/core/closeout_gates.py`, `deskops/core/closure.py` y `deskops/core/review.py` — la evidencia de cierre declarada al crear la tarea, el commit de cierre y los recibos de revisión.
- `deskops/core/doc_access.py` — lectura/escritura de documentos modelados a través de sldb y el registro de artefactos del que se genera la gramática `add`/`edit`/`list`/`show`.
- `deskops/core/prompt_view.py` y `deskops/core/task_view.py` — las vistas del núcleo que el dispatch convierte en `prompt.md`: una sola vista, con o sin lanzamiento.

Contrato de import: `core` solo importa `sldb`, `pydantic` y la biblioteca estándar; no importa `ops`, `runtime`, `operations`, `surfaces` ni `subprocess`. Los efectos llegan inyectados desde `operations`.

## Operación y mantenimiento: `deskops.ops` y `deskops.operations`

Átomo: `atom-la-forma-de-cada-artefacto-la-declara-su-modelo-y-el-registro-genera-add-edit-list-show`

`deskops/ops/` mantiene el desk sano consumiendo el núcleo: el diagnóstico de salud (`deskops/ops/doctor_findings.py`, que delega el diagnóstico del store en sldb), el bootstrap de la máquina y el scaffold del desk (`bootstrap.py`, `desk_seed.py`, `desk_inspection.py`), las migraciones (`deskops/ops/migrations/`), el registro de repositorios, los chequeos de grafo (`deskops/ops/graph/`: snapshot, vecinos, referencias perdidas, reflexión) y la selección de tests que cubren lo cambiado (`deskops/ops/targeted_tests.py`). Puede importar `core`, adaptadores de `runtime` y `sldb`; no importa `operations` ni `surfaces`.

`deskops/operations/` es el contrato de operación y mantenimiento hacia arriba: un solo paquete, `deskops/operations/__init__.py`, con la fachada `DeskopsOperations` — una operación por verbo del CLI, sin lógica propia salvo construir argumentos y delegar en el servicio dueño (core, ops o runtime). Es la única puerta que usan las superficies y el MCP, y reexporta perezosamente los nombres que aquéllas necesitan de las capas bajas.

## Uso: `deskops.surfaces` y `deskops.runtime`

Átomo: `atom-el-mcp-de-deskops-cubre-el-uso-diario-del-cli-y-deja-fuera-administracion-e-instalacion`

La capa de uso son superficies delgadas sobre operations, más los adaptadores que tocan el mundo:

- `deskops/surfaces/cli/` — el CLI escrito a mano: `main.py` construye el parser con `build_parser` (la autoridad de qué comandos existen), `registry.py` declara cada comando una vez y `commands/` pone un handler fino por familia que delega en `deskops.operations`.
- `deskops/surfaces/mcp_extension.py` y `deskops/surfaces/mcp_surface.py` — el MCP: el servidor es el de sldb con esta extensión, y `MCP_SURFACE` declara como dato qué comandos del CLI cubre el MCP (los de uso diario) y cuáles quedan fuera (administración, instalación y proceso, con su motivo). Se instala con `deskops mcp install`.
- `deskops/surfaces/view/` — las vistas de solo lectura para la UI (`deskops view board|task|drawer|inbox|agents`), que leen el desk a través de operations.
- `deskops/runtime/` — los efectos: git (`git.py`, `git_files.py`, `git_refs.py`), scion y paseo (`scion.py`, `paseo.py`, `dispatch.py`), herdr (`herdr.py`, `supervise.py`, `initializer.py`), la cola del host (`queue.py`), `integrate` y los ganchos post-transición (`hooks.py`).

Contrato de import: `runtime` no importa `ops`, `operations` ni `surfaces`; `surfaces` llega a las capas bajas solo por `operations`, más los tipos y datos de `core` de su allowlist en `pyproject.toml` (modelos, `errors`, `config`, `paths`, `about`, `project_identity`, `doc_readability`).

## deskops sobre `sldb.api`

Átomo: `atom-deskops-es-un-paquete-sobre-sldb-api-y-no-importa-internos-de-sldb`

deskops es un paquete sobre sldb, no una reimplementación: la capa de infraestructura (modelos `StructuredNLDoc`, templates reversibles, stores, extracción y edición de campos, grafo) es de sldb, y la puerta estable a ella es `sldb.api`. Ningún módulo de deskops importa internos de sldb, salvo la ruta rápida del residente (`deskops/surfaces/cli/thin.py`), que existe para arrancar en milisegundos. Lo modelado del workflow —tareas, transiciones, compuertas, tipos y evidencia, recibos, ritos, fases, board, inbox y drawer— es dato en el store de sldb y lo evalúan sus reglas, aristas y vistas; deskops conserva como código propio lo que sldb no puede ser: dispatch y runtimes, git, la cola, herdr, el lanzador de revisores y el CLI delgado. Cuando algo genérico falta en sldb, se pide por su inbox y no se construye un rodeo en deskops. La guarda es `tests/arquitectura/test_sldb_solo_por_api.py`.

## Cómo leer esta página con los demás docs

Átomo: `atom-cada-seccion-de-los-docs-de-deskops-cita-el-atomo-del-que-se-materializa`

Cada sección de esta página cita su átomo, como el resto de docs de deskops: la regla sustantiva vive primero en el átomo (`desk/atoms/`, creado con `deskops add atom` y validado con `deskops atoms validate --all --root .`) y el doc la refleja. Para el recorrido completo de un desk, `docs/operator-manual.md`; para la primera tarea, `docs/quickstart.md`; para la política del workflow, `docs/workflow-policy-reference.md`; para las preguntas de primer uso, `docs/faq.md`.
