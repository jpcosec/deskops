---
sldb:
  by: agent
  at: '2026-12-17T16:15:10Z'
  authority: generated
  via: create_document
# unclear | suggestion | alert
kind: suggestion
# e.g., other_repo
sender_project: antonia-lab
# e.g., target_repo
target_project: deskops
# ISO 8601 timestamp
created_at: '2026-12-17T13:14:57'
# open | closed
status: open
# project identity that acknowledged the note
# ISO 8601 timestamp, set when acknowledged
# why the note was acknowledged; empty when no reason was given
ack_reason: ''
# conversation thread/message the note came from, e.g. #hilo/1234
---

# El estado vivo de la coordinación debería vivir en el desk

_Describe the incoming message with enough evidence to triage._

Coordinando antonia-lab terminé llevando el estado vivo en un .md aparte (/mnt/ssd/coordinacion/antonia-lab/ESTADO-AHORA.md) porque el desk no lo guarda. Lo que faltó en deskops, visto en uso real (17-12):
1. Un run lanzado fuera de dispatch (herdr + Claude Code) no tiene dónde guardar pane, worktree, rama, brief, entrega ni modelo; tampoco se puede pasar de in_progress a success/failure (runs register solo agrega líneas) ni se enlaza con el closeout (closeout resolved-by deja run_id null).
2. La tarea no cambia de estado al lanzarse: sigue en draft mientras el ejecutor trabaja. Falta un «en curso por run X».
3. No hay dónde poner decisiones abiertas para el humano (no bloqueantes) ligadas a una tarea, que hoy van en un .md.
4. Una vista de una pantalla para retomar tras compactar: tareas abiertas + runs en curso + jobs de queue + decisiones abiertas.
5. integrate no cubre el caso común: rebase sobre dev, regenerar generados que chocan, push HEAD:dev, closeout con el hash ya en dev.
Con eso el .md desaparece.
