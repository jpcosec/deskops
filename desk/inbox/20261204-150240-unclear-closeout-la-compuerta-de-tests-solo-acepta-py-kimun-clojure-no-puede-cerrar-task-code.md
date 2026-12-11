---
sldb:
  by: agent
  at: '2026-12-11T23:05:22Z'
  authority: generated
  via: save_document_payload
# unclear | suggestion
kind: unclear
# e.g., other_repo
sender_project: kimun
# e.g., target_repo
target_project: deskops
# ISO 8601 timestamp
created_at: '2026-12-04T15:02:40'
# open | closed
status: closed
# project identity that acknowledged the note
acknowledged_by: deskops
# ISO 8601 timestamp, set when acknowledged
acknowledged_at: '2026-12-11T20:05:22'
# why the note was acknowledged; empty when no reason was given
ack_reason: Pasa a la tarea task-la-compuerta-de-evidencia-de-closeout-acepta-los-tests-del-toolchain-del-repo-no-solo-py-bajo-tests
# conversation thread/message the note came from, e.g. #hilo/1234
---

# closeout: la compuerta de tests solo acepta .py; kimun (Clojure) no puede cerrar task.code

_Describe the incoming message with enough evidence to triage._

La compuerta de tests de closeout (deskops/services/closeout_gates.py, reference_points_to_test) solo acepta un .py existente bajo tests/. kimun es Clojure (test/kimun/**/*.cljc, bb test), así que ninguna task.code de kimun puede cerrarse con closeout commit ni resolved-by (este último también exige .py). Hoy se cierran por supersede, que salta las compuertas y dice 'el sujeto ya no existe', lo que no es cierto: kimun 391df437 (doctor) y 4b0bd65d (anclaje recursivo). Pedido: que la compuerta acepte los tests del toolchain del repo (p. ej. *_test.clj[cs] bajo test/, o un patrón declarado en la config del desk). Nota original en kimun desk/inbox/20261116-202851 (2026-11-16), que había quedado dirigida a kimun mismo.
