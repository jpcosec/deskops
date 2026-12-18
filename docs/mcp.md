# MCP de deskops: una herramienta por operación

El servidor es un FastMCP generado en `deskops/surfaces/mcp.py`, que recorre
`deskops.operations.interface.__all__` y registra cada operación como herramienta
(`python -m deskops.surfaces.mcp` lo sirve por stdio). El nombre, los parámetros y la
descripción de cada herramienta salen de la función; el CLI recorre la misma interfaz,
así que ambos no se separan.

- Las operaciones de solo lectura se anotan `readOnlyHint`; las que escriben, no.
  `destructiveHint` es siempre falso.
- Una operación que declara `surfaces=("cli",)` (las de instalación, como `deskops init`
  o `deskops bootstrap`) no se registra como herramienta.
- Las lecturas devuelven datos estructurados.

Los comandos que existen son los de `deskops --help`; el detalle de cada uno está en
`deskops <comando> --help`.
