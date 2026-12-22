---
sldb:
  by: agent
  at: '2026-12-22T03:00:24Z'
  authority: generated
  via: create_document
# unclear | suggestion | alert
kind: suggestion
# e.g., other_repo
sender_project: deskops
# e.g., target_repo
target_project: deskops
# ISO 8601 timestamp
created_at: '2026-12-22T00:00:14'
# open: the note is deleted on ack, never closed
status: open
# project identity that acknowledged the note
# ISO 8601 timestamp, set when acknowledged
# why the note was acknowledged; empty when no reason was given
ack_reason: ''
# conversation thread/message the note came from, e.g. #hilo/1234
---

# worktrees finish: ajustes tras el primer uso real

_Describe the incoming message with enough evidence to triage._

Primer uso real de `deskops worktrees finish` (2026-12-21): cerró los worktrees de deskops #14 y Governance #172 y limpió 4 fantasmas y una copia vacía en robocop2. Cuatro ajustes, por utilidad:

1. Un archivo ignorado que es un enlace simbólico (o una carpeta que solo tiene enlaces) no se pierde al borrar el worktree. Hoy frena wt-adj14-arreglo y wt-adj16 de mepu en robocop2, cuyo .env y data son enlaces al clon.
2. runs/ frena a todo worktree donde se corrió una revisión de deskops. Debería copiarse al runs/ del clon antes de borrar.
3. `.terraform/` es caché. `.ci/` (certificados del pase de mepu) no lo es: conviene decidir dónde se guardan antes de borrar.
4. La cuenta de gh: en robocop2 el gh elige la cuenta por carpeta y /mnt/ssd/repos no está asociada a la de AntonIA, así que finish recibe 404. Se resolvió pasando GH_TOKEN. Con varias cuentas en gh, finish podría probar la que sí ve el repo.

De la nota 20261221-213702 quedan pendientes las reglas 1, 2 y 4: crear worktrees ligados a una tarea, borrarlos al cerrarla y el límite por repo.
