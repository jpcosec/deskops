---
# unclear | suggestion
kind: unclear
# e.g., other_repo
sender_project: mepu_ocs_dev
# e.g., target_repo
target_project: deskops
# ISO 8601 timestamp
created_at: '2026-12-07T23:22:35'
# open | closed
status: closed
# project identity that acknowledged the note
acknowledged_by: deskops
# ISO 8601 timestamp, set when acknowledged
acknowledged_at: '2026-12-11T20:05:23'
# why the note was acknowledged; empty when no reason was given
ack_reason: Pasa a la tarea task-la-compuerta-de-evidencia-de-closeout-acepta-los-tests-del-toolchain-del-repo-no-solo-py-bajo-tests
# conversation thread/message the note came from, e.g. #hilo/1234
---

# Desde mepu (07-12): con .sldb fuera de git (.gitignore), dispatch reap/_

_Describe the incoming message with enough evidence to triage._

Desde mepu (07-12): con .sldb fuera de git (.gitignore), dispatch reap/_integrate_branch falla en _commit_run_store («no se pudo commitear el RunDoc ... paths are ignored ... .sldb») y deja la rama del ejecutor sin integrar; tuve que hacer a mano el cherry-pick a task/<id> y borrar el worktree. También: promote inbox-to-drawer-task y message send --to deskops desde johanes buscan el store en /home/jp/proyectos/SLDB_1/deskops/.sldb; closeout resolved-by solo acepta --test .py (una task.docs/decision cerrada por un ADR no tiene cómo); el revisor runtime-pi-con-anthropic-haiku no tiene clave en robocop2.
