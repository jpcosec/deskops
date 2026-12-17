# Pedidos de MEPU (16-12): un agente trabajó fuera del desk o lo usó mal

Triaje de la nota 20261216-135651. Cada punto va a una tarea, a un plan que ya existe o a otro repo.

| # | Pedido | Destino |
|---|---|---|
| 1 | El arranque de sesión orienta con el desk; la memoria del agente no guarda reglas | Hooks declarados por tipo (principios §3, tareas C6–C8); el skill use-deskops dice que la memoria no guarda reglas ni estado |
| 2 | Avisar de commits a la rama de integración sin tarea | Hook de git en el plan de cambio del repo (integraciones.md, decisiones abiertas) |
| 3 | Las tareas trabajadas a mano quedan en draft para siempre | Estados y botón de aceptar en la UI (C8); actor humano en las reglas (pedido 3 de sldb) |
| 4 | El error de closeout en una tarea draft no sugiere resolved-by | Tarea: mensajes y flags de la CLI de deskops2 que pidió MEPU |
| 5 | message send acepta un cuerpo vacío y no siempre da la ruta | Misma tarea (la ruta y el commit solo de desk/ ya se arreglaron el 16-12) |
| 6 | promote inbox-to-drawer-task sin --inherits-from | Misma tarea |
| 7 | Proyecciones (pistas.yml) mantenidas a mano | Materialización desde el desk: es de MEPU, declarar la vista; deskops ya da vistas |
| 8 | La política de tests no vive en el desk | Ritual de testing y Validation por tarea mandan (regla sin sobretesteo); doctor que compare con AGENTS.md queda en el cajón |
| 9 | Ruido "Sections rebuild" de worktrees borrados | sldb (section_sync.py), nota a su inbox |
| 10 | advance se colgó sin salida | Sin reproducción; se reabre si vuelve a pasar |
