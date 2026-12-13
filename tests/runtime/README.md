# tests/runtime — capa runtime (efectos)

Tests de la capa `deskops.runtime`: lo que toca el mundo (git, scion, herdr,
paseo, cola, wake, dispatch, supervision), adaptadores sin decisiones del
workflow. A diferencia de `tests/core/`, aquí sí puede haber subprocesos: el
código bajo prueba es justamente el que spawnea o habla con esos ejecutores,
con fakes o binarios de mentira según el caso.

La convención general está en `../README.md`.
