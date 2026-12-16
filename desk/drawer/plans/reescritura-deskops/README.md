# Reescritura de deskops

Decisión de JP (2026-12-15): **reescribir deskops** en lugar de migrar el código actual. Hoy son 37.400 líneas,
y el núcleo real del flujo de trabajo son unas 9.000. El resto es:

- **Superficies repetidas:** los mismos 136 comandos escritos tres veces (CLI, MCP y fachada), en 11.000 líneas.
- **Orquestación de agentes:** 4.900 líneas que son trabajo de scion y paseo.
- **Cierre:** 4.000 líneas de código alrededor de reglas que ya son datos.
- **Legado y migraciones:** 2.200 líneas.

## Contrato

- La especificación es `docs/reconstruccion/`: dice qué hace deskops, no cómo.
- **Se conserva lo que es dato:** los 24 tipos de documento (sus contratos), las 19 reglas, el grafo del ciclo de
  vida, los ritos y las plantillas. Se copian, no se reescriben.
- **Una sola declaración de operaciones.** El CLI y el MCP se generan desde ella (la taxonomía con fastmcp que
  se decidió el 2026-11-25).
- **Las vistas son vistas declaradas en sldb** (`ViewDoc`), no código.
- **El despacho sale de deskops.** deskops escribe el run y lee el resultado; lanzar, supervisar, cosechar e
  integrar pasan a scion y paseo.
- **Sin legado:** sin migraciones de desks viejos, sin `legacy-resolved`, sin alias deprecados. Los repos que
  usan deskops migran con un `MIGRATE.md`.
- **Presupuesto: 7.000 líneas de Python como máximo** para todo el paquete nuevo. Cada tarea tiene el suyo, y
  pasarlo es una señal de que algo que debería ser dato se está escribiendo como código.

## Cómo se hace sin romper a nadie

El paquete nuevo crece **al lado del actual**, en `deskops2/` dentro de este mismo repo. El paquete viejo no
se toca, salvo para arreglar bugs. El corte es un solo paso al final (R8): cuando la suite de aceptación pasa
contra el paquete nuevo, `deskops2` pasa a llamarse `deskops` y el viejo se borra.

## Tareas

| Id | Tarea | Depende de | Presupuesto |
|---|---|---|---|
| R1 | Suite de aceptación independiente de la implementación | — | sin presupuesto (son tests) |
| R2 | Núcleo: tipos, reglas, ciclo de vida y ritos como datos, y acceso a sldb | — | 2.000 |
| R3 | Una declaración de operaciones de la que salen el CLI y el MCP | R2 | 800 |
| R4 | Operaciones del flujo: crear, editar, avanzar, revisar y cerrar | R3 | 1.800 |
| R5 | Conocimiento y comunicación: átomos, dominios, cajón, inbox, mensajes y registro | R3 | 1.200 |
| R6 | Vistas como `ViewDoc` | R4 | 300 |
| R7 | Interfaz con los runtimes: escribir el run, leer el resultado y el pedido a scion y paseo | R4 | 500 |
| R8 | Corte: la aceptación en verde, renombre, `MIGRATE.md` y borrar el paquete viejo | R1, R4–R7 | — |

R1 y R2 van en paralelo. R4 y R5 también. R6 y R7 también, una vez que R4 cerró.

## La suite de aceptación (R1)

De los 158 archivos de test actuales, 60 prueban por el CLI sin importar partes internas. Esos se convierten en
la suite de aceptación: cada test llama a un comando y mira el desk, la salida y git, y corre contra la
implementación que diga una variable (`DESKOPS_IMPL=viejo|nuevo`). Con el paquete viejo tiene que pasar entera
desde el día uno: es la red. Los 98 archivos que importan partes internas no se portan. Si alguno prueba un
comportamiento que la especificación nombra y nadie más cubre, se reescribe como test por el CLI.
Los tests de orquestación (despacho, cosecha, integrar) quedan fuera, porque esa responsabilidad sale de deskops.
