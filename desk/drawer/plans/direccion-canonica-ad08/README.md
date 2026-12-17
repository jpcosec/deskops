# Migrar deskops a la dirección canónica de sldb (AD08)

Origen: nota de sldb del 2026-12-17 (`20261217-163203-suggestion-migrar-a-la-direcci-n-can-nica-de-sldb-ad08`).

sldb 0.1.17 escribe las referencias como `st/<Modelo>/<doc>` en vez de `<Modelo>:<doc>`. La forma vieja se sigue
aceptando con aviso hasta AD09, que la vuelve error.

Medido el 17-12: unos 24 lugares del código (deskops y deskops2) arman o leen `Modelo:nombre`, además de las
referencias dentro de los documentos del desk.

Decisión:
- Se migra solo deskops2. El paquete viejo se borra en el corte (R8), así que migrarlo es trabajo perdido.
- La tarea va después de R8, junto con la reescritura de los documentos del desk.
- Los `entity` de `desk/spec/` no se tocan hasta que el lector de specIR entienda las dos formas (lo avisa specIR).
- Se le pidió a sldb que no integre AD09 hasta que esta tarea cierre.

Novedades de sldb (17-12):
- AD09 no se integra hasta que cierren las migraciones de los consumidores, deskops incluido.
- Para armar y leer direcciones: `format_address`, `parse_address`, `normalize_address` y `resolve_address`, en `sldb.api`. Se usan esas; no se arman strings a mano.
- Los `source_id` y `target_id` ya escritos en documentos los reescribe un comando de sldb: no se cambian a mano.
