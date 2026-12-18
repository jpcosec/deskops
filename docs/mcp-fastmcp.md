# FastMCP contra `sldb mcp` con una extensión de deskops: qué funciona y qué no

Verificación hecha con **fastmcp 4.2.9** y **mcp 2.3.0** (el SDK que `sldb` declara como
`mcp>=2.2`). La tarea nombraba FastMCP v3; los cuatro comandos siguen existiendo en la 4.x,
con diferencias que importan (abajo). El servidor probado es el de sldb tal cual:
`python -m sldb mcp --store <repo>/.sldb --level 0 --extension deskops.surfaces.mcp_extension:register`,
donde `deskops.surfaces.mcp_extension` es una extensión mínima de sonda con dos herramientas
(`deskops_probe_ping`, `deskops_probe_models`). La prueba quedó como test versionado en
`tests/test_fastmcp_client.py`; sin `fastmcp` o sin el extra `mcp` de sldb en el entorno, se salta.

## `fastmcp call` — funciona

Contra el comando stdio anterior devuelve la respuesta de la herramienta de la extensión
(`structured_content` con `pong`/`level`/`actor`). También vale un MCPConfig JSON como spec.
El servidor de sldb no es un servidor FastMCP (es un `MCPServer` del SDK `mcp` envuelto por
`SignalServer`), pero eso no impide hablarle por el protocolo: para el cliente da igual.

## `fastmcp generate-cli` — funciona, con forma de dos niveles

Acepta el MCPConfig JSON (no tiene `--command`) y escribe `cli.py` más `SKILL.md`. Ojo: el CLI
generado **no** es una suborden plana por herramienta, como decía el ADR de taxonomía; es
`python cli.py call-tool <herramienta> --arg valor`, con además `list-tools`, `read-resource`,
etc. La sonda se invoca (`call-tool deskops_probe_ping --message desde-cli`) y el SKILL.md la
documenta con su esquema.

## `fastmcp inspect` — solo con un `.py` que exporte el servidor

No inspecciona el comando `sldb mcp` ni un MCPConfig (lo rechaza). Sí funciona si hay un
archivo Python que construye el servidor y lo exporta, p. ej. `server = build_server(store,
..., extensions=[register])`, y se lo das como `srv.py:server`: lista las 15 herramientas
(reconoce el `MCPServer` de sldb pese a no ser FastMCP) y `--format mcp` da el JSON del
protocolo. Consecuencia: inspeccionar «el servidor de sldb» exige ese wrapper `.py` versionado
o generado; no hay forma de inspeccionar el entry point CLI directamente.

## `fastmcp install` — instala, pero la entrada no sirve por stdio

`install claude-code` tampoco acepta un MCPConfig («MCPConfig files are not supported for
installation») y exige el mismo `.py` que exporta el servidor. Con él, y con el binario
`claude` presente, registra el servidor en Claude Code — pero la entrada que escribe es
`uv run --with fastmcp --with-editable … fastmcp run srv.py` **sin** `--transport stdio`, y
`fastmcp run` por defecto levanta streamable-http en el puerto 8000. Claude Code habla con sus
servidores por stdio, así que tal cual está instalada no responde (comprobado: el arranque por
HTTP falla y la conexión se cierra). Añadiendo `--transport stdio` a mano, el mismo `fastmcp run
srv.py` responde a `call` correctamente.

## Límites que quedan para las tareas siguientes

- El artefacto que FastMCP quiere (un `.py` que exporta el objeto servidor) no es el que hoy
  expone sldb (un comando `sldb mcp` con `--extension`). Para `inspect`/`install` hace falta
  mantener ese wrapper como parte de la superficie, o esperar a que el servidor sea FastMCP.
- `install claude-code` no deja un comando stdio válido contra un servidor MCP «clásico»:
  hay que corregir la entrada a mano o instalar el comando
  `python -m sldb mcp --store … --extension deskops.surfaces.mcp_extension:register` en el cliente.
- `generate-cli` no produce el CLI agrupado (un subcomando por operación) que la tarea del CLI
  generado imaginaba: produce un cliente plano `call-tool <tool>`, útil como SKILL.md pero no
  como sustituto del CLI humano.
- Nada de esto exige tocar sldb: la extensión `register(server, context)` alcanza. Lo que
  falta es del lado de FastMCP (specs de `inspect`/`install`) y de la forma del servidor.
