# Suite de tests por capa

La suite se ordena por capa de uso, además de las carpetas previas
(`tests/acceptance`, `tests/arquitectura`). La suite vieja (`tests/test_*.py`
en la raíz) está retirada por completo: cada archivo se mudó a su capa o se
borró por fijar implementación. El inventario histórico
de ese retiro, archivo por archivo y con su condición de borrado, está en
[`RETIRO.md`](RETIRO.md); la suite nueva no importa de la suite vieja (lo vigila
`tests/arquitectura/test_suite_retirement.py`) y los helpers compartidos viven en
módulos de soporte (`closeout_desk.py`, `activation_receipts.py`).

## Capas

- `tests/core/` — escenarios del núcleo contra las reglas, **sin subprocesos**.
  El código bajo prueba corre en proceso (servicios de `deskops.core` tras la
  fachada `DeskopsOperations`, `lifecycle.take`, …).
- `tests/ops/` — operación contra repos git temporales: lo que la operación
  deja en disco (un `init` que `sldb stores check` acepta, un cierre con su
  commit, …) se verifica sobre un repo git real creado por la fixture.
- `tests/runtime/` — adaptadores que tocan el mundo (`deskops.runtime`: git,
  scion, herdr, paseo, cola, wake, dispatch, supervisión); sin el ban de
  subprocesos de `tests/core/`.
- `tests/operations/` — el contrato de operaciones (`deskops.operations`:
  una función por operación, la que publica MCP; compone `core`, `ops` y
  `runtime`), sin el ban de subprocesos de `tests/core/`.
- `tests/surfaces/` — contrato de superficies (CLI y MCP llegan a la misma
  operación); incluye los once archivos de la suite vieja retirados en el
  décimo tramo, que ejercitan la CLI como superficie.

## Fixtures (`tests/conftest.py`)

- `desk`: un desk recién inicializado (`deskops init` en `tmp_path`, vía el
  template de sesión) con una tarea `task.code` mínima ya creada (título,
  goal, scope y validation). Devuelve `ExampleDesk(root, task_id)`.
- `git_repo`: un repo git temporal (`git init` en `main`, usuario de prueba y
  un commit inicial). Devuelve el `Path` del repo.
- `no_subprocess`: parchea `subprocess.run`, `subprocess.Popen` y
  `subprocess.check_output` para que fallen. Útil fuera de `tests/core`.

## La regla sin subprocesos en `tests/core`

`tests/core/conftest.py` aplica el ban de `no_subprocess` **autouse durante la
llamada** de cada test de la carpeta: si el código bajo prueba spawnea un
subproceso, el test falla con `AssertionError`. La fase de setup no está
baneada (las fixtures preparan repos/stores con git; eso es infraestructura
del test, no el código bajo prueba).

Excepción explícita y única: un módulo que ejercite un cierre que exige
commits git reales puede marcarse a nivel de módulo con
`pytestmark = pytest.mark.allow_subprocess` (hoy `test_escenarios.py`, los
escenarios W3/W5). Los tests nuevos del núcleo no se marcan.

## Goldens

Los goldens de `--help` (`tests/fixtures/golden/help/`) se borraron con esta
suite: la ayuda es superficie y se cubre en `tests/surfaces` (E2), no fijando
bytes de argparse. Los demás goldens de salida se borraron con el retiro de la suite vieja
(`test_output_goldens.py`, `test_scaffold_golden.py`, `test_view_goldens.py`
fijaban bytes/hash, no capacidad); los fixtures de `tests/fixtures/golden/`
que aún usan otros tests se conservan.
