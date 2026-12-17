# Cómo cambia deskops (2026-12-16)

Decidido con JP. Base: `docs/reconstruccion/principios.md`, `codigo.md`, `a-specir.md`.

| # | Paso | Depende de |
|---|---|---|
| 1 | Limpiar `desk/`: recibos de tareas cerradas, directorios vacíos, campos y modos legacy | nada |
| 2 | Corte: deskops2 pasa a `deskops`, se borra el paquete viejo, `MIGRATE.md` para los stores consumidores (tarea R8) | R6, R7 |
| 3 | El spec de deskops como datos (clases, tipos, estados, reglas, hooks) con los modelos de specIR | respuesta de specIR |
| 4 | Modelos en las tres clases; tipos declarados (`create_model`, `__inherits__`); borrado declarado | 2, 3 |
| 5 | El conocimiento pasa a specIR, repo por repo, con alias temporales que se borran al final | specIR declara sus modelos; 4 |
| 6 | Documentos nuevos: pregunta a una persona (HITL) y decisión liviana | 4 |
| 7 | Hooks al crear y al borrar, eventos de anclaje, oyente y Jev | stream de eventos de sldb |
| 8 | La UI arma sus pantallas desde los tipos declarados | 4 |
