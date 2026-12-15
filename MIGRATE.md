# MIGRATE: fuera los shims de compatibilidad de la raíz de `deskops`

Los shims de compatibilidad que vivían directamente en la raíz del paquete
`deskops/` se borraron: el código importa ahora por su ruta de capa. La única
excepción temporaria es `deskops/models` (ver abajo).

| Ruta borrada | Ruta nueva |
|---|---|
| `deskops.doc_access` | `deskops.core.doc_access` |
| `deskops.bootstrap` | `deskops.ops.bootstrap` |
| `deskops.paths` | `deskops.core.paths` |
| `deskops.lifecycle` | `deskops.core.lifecycle` |
| `deskops.mcp_extension:register` | `deskops.surfaces.mcp_extension:register` |
| `deskops.cli.main` | `deskops.surfaces.cli.main` |
| `deskops.cli.thin:main` | `deskops.surfaces.cli.thin:main` (el entry point de consola ya apuntaba ahí) |
| `deskops.cli.commands.*` | `deskops.surfaces.cli.commands.*` |
| `deskops.services` (paquete vacío, solo docstring) | sin destino: usar `deskops.operations` y los módulos de `deskops.core.*` |
| `deskops.models:<Doc>` en un `.sldb/store.yaml` | `deskops.core.models:<Doc>` (cómo, abajo) |

`deskops.operations` no cambió de ruta; sigue siendo la fachada de operaciones.

## Qué tiene que hacer un repo consumidor

Solo si su `.sldb/store.yaml` todavía declara la forma vieja (ver el grep de
abajo): reemplazar `deskops.models:` por `deskops.core.models:` y
`path: deskops/models/` por `path: deskops/core/models/`:

```bash
sed -i 's|deskops\.models:|deskops.core.models:|g; s|path: deskops/models/|path: deskops/core/models/|g' .sldb/store.yaml
sldb stores build --store .sldb
deskops doctor --root .
git commit -am "[skip ci] store: modelos deskops a deskops.core.models"
```

## Cómo saber si tu repo está afectado

```bash
grep -rn "deskops\.models:\|path: deskops/models/" .sldb/store.yaml
```

Si el grep no devuelve nada, no hay nada que migrar.

## Modelo FAQ viejo (`FAQDoc`)

`desk update` ya no migra el modelo FAQ viejo (`FAQDoc` registrado como
`deskops.models:FAQDoc`; el nombre actual es `DeskFAQDoc`): sldb decidió no
exponer los loaders del layout viejo que esa migración usaba. Si `desk update`
detecta ese modelo, imprime el aviso y hay que reconstruir el store:

```bash
sldb stores build --store .sldb
```

## Por qué `deskops.models` sigue existiendo (por ahora)

El shim `deskops/models/__init__.py` se mantiene **solo** porque los
`.sldb/store.yaml` de los repos consumidores (y el `~/.sldb` global) declaran
`model_ref deskops.models:<Doc>` con `path: deskops/models/<archivo>.py`.
Borrarlo los rompería a todos a la vez, y nadie migra repos ajenos desde aquí:
cada repo migra cuando quiere, con el `sed` de arriba. El shim se borra cuando
ningún store lo declare. El repo `deskops` y sus fixtures ya usan la forma nueva.
