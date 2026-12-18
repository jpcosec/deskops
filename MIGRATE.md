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
