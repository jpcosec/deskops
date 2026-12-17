# Superficies: por dónde se usa

Las cinco superficies son delgadas: todas llaman a **las mismas operaciones** (ver
[operaciones.md](operaciones.md)) y ninguna tiene reglas propias. Una regla vive una sola vez, en el modelo o en
el grafo, y todas las superficies la ven igual.

## 1. CLI

- Un comando por operación, con la forma `deskops <verbo> [<tipo>] [args]`. La gramática de documentos
  (`add`, `edit`, `list`, `show` por tipo) **sale del registro de tipos**: sumar un tipo de documento suma sus
  cuatro verbos sin escribir comandos.
- Cada comando declara si escribe y en qué grupo va (uso diario o administración). Esa declaración la leen el
  MCP y la skill.
- Los errores salen por stderr con un código distinto de 0. Cuando un error tiene arreglo conocido, se agrega
  una línea `deskops: <comando que lo arregla>`.
- Las salidas tienen formato texto y JSON.

## 2. MCP

- Un servidor MCP por stdio que expone como herramientas las **operaciones de uso diario** (los de
  la tabla de [operaciones.md](operaciones.md)). Administración, instalación y lo que depende de la máquina quedan fuera, cada uno con su motivo
  declarado.
- Cada herramienta tiene el mismo nombre, los mismos parámetros y los mismos errores que su comando.
- El MCP es una **extensión del servidor MCP de la plataforma de documentos**: el mismo servidor sirve las
  herramientas genéricas del store (buscar, leer, validar) y las de deskops.
- Un comando de instalación lo registra en el cliente del agente (por ejemplo Claude Code), con la raíz del repo
  como carpeta de trabajo. También existe una simulación que solo imprime el comando.

## 3. Vistas para una UI

Las vistas son JSON de solo lectura y tienen un **número de contrato**. Una UI **lee el desk solo por las
vistas y escribe solo por las operaciones**: no lee archivos del desk ni reimplementa reglas.

| Vista | Contiene |
|---|---|
| **board** | Una columna por nodo del ciclo de vida, con las tarjetas de sus tareas. Además las pills del board, las fases y los conteos por nodo y de compuertas cumplidas. |
| **task** | La tarjeta más las secciones de la tarea, las próximas acciones, sus recibos (con si siguen intactos) y una `revision`. |
| **drawer** | Los ítems del cajón con extracto y el comando para escribir una tarea desde cada uno. |
| **inbox** | Las notas con emisor, destino, fecha, tipo, cuerpo y `revision`. |
| **agents** | Los agentes vivos de la máquina y los últimos runs, con si su tarea sigue en el board. |

**Tarjeta de tarea:** `id`, `title`, `status`, `task_type`, `current_node`, `tags`, `owner` y `host` (sacados de
los tags `owner:` y `host:`), `pills`, `atoms` (referencias a átomos de specIR), `gates` (cada compuerta con si se cumple), `gates_holding`/`gates_total`,
`closeout` (la evidencia declarada y la encontrada) y `path`.

**Escritura con control de concurrencia:** la `revision` es un ETag. Una acción de la UI (avanzar una tarea,
reconocer una nota) manda la `revision` que leyó, y si el documento cambió entretanto, la acción se rechaza
con un conflicto en lugar de pisar el cambio.

**Lo que una UI no debe inventar:** si no hay una operación para algo (por ejemplo graduar una pill desde la
tarjeta), el botón aparece deshabilitado con el motivo. Las métricas son solo conteos que se pueden derivar,
nunca porcentajes inventados. Si una referencia no resuelve, va a `errors` en lugar de dibujarse.

## 4. Skill para agentes

Un archivo de instrucciones para agentes (una "skill") con el mapa de comandos, **generado** desde la
declaración del CLI. Le dice a un agente qué comandos usar para cada intención y le prohíbe editar a mano los
documentos con tipo y los diagramas generados.

## 5. Las propias carpetas del repo

El desk es Markdown legible y versionado. Los documentos de ejecución se borran al terminar, así que el desk
muestra solo el trabajo vivo; lo ya terminado se lee en el historial de git. Una persona puede leerlo en su editor o en la web de git. Escribirlo a
mano está permitido, pero la escritura pasa por las mismas reglas cuando se registra, y lo recomendado es
usar las operaciones.
