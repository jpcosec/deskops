# Cuatro átomos que ya no calzan con el código: preguntas para JP

Origen: capacidades-y-codigo.md (3644887c6). No se cambió ni el átomo ni el código; se espera la respuesta.

## 1. atom-cross-desk-inbox-delivery-is-verifiable-and-acknowledgeable
- Dice: `message ack` cierra la nota y registra quién y cuándo.
- El código (deskops2 `message_ack`): borra la nota y anota el motivo en `desk/retirements.jsonl`; el borrado queda en git.
- Recomiendo: corregir el átomo para que diga lo que hace el código, que es tu regla del 16-12 (un documento de ejecución termina borrado y el borrado queda en git).

## 2. atom-graph-export-y-self-reflection-escriben-su-salida-derivada-en-sldb-cache
- Dice: la salida derivada va a `.sldb_cache`.
- El código (deskops `write_self_reflection_report`): la guarda como dato derivado en el índice del store (la SQLite de `.sldb/core`), o en un archivo si se pide. `.sldb_cache` ya no existe; deskops2 no tiene esta función.
- Recomiendo: retirarlo como reemplazado por "lo derivado vive en el índice del store", que es lo que decidiste al dejar de escribir caché a disco.

## 3. atom-deskops-imports-sldb-cli-helpers-from-their-current-modules
- Dice: deskops importa los helpers de sldb desde sus módulos `sldb.cli.*`.
- El código: deskops2 solo importa de `sldb.api`, y una prueba de arquitectura lo exige.
- Recomiendo: retirarlo; la regla vigente es "la única puerta a sldb es su API".

## 4. atom-build-neighbours-de-absolute-paths-resuelve-el-registro-con-resolve-registered-root
- Dice: en `deskops/absolute_paths.py`, `build_neighbours` resuelve cada repo con `resolve_registered_root`.
- El código: el archivo hoy está en `deskops/ops/absolute_paths.py` y el docstring no lo dice. deskops2 no tiene `build_neighbours`; el paquete viejo se borra en el corte.
- Recomiendo: retirarlo en el corte, salvo que quieras que deskops2 tenga esa capacidad; en ese caso queda como capacidad por implementar.
