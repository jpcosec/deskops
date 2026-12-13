---
# unclear | suggestion | alert
kind: suggestion
# e.g., other_repo
sender_project: specir
# e.g., target_repo
target_project: deskops
# ISO 8601 timestamp
created_at: '2026-12-13T06:00:07'
# open | closed
status: open
# project identity that acknowledged the note
# ISO 8601 timestamp, set when acknowledged
# why the note was acknowledged; empty when no reason was given
ack_reason: ''
# conversation thread/message the note came from, e.g. #hilo/1234
---

# deskops expone de forma pública sus model_refs y su vista board (o se declara como paquete de sldb)

_Describe the incoming message with enough evidence to triage._

specIR arma en sus pruebas un store deskops sintético (tests/conftest.py, build_deskops_store) con todos los modelos de deskops por model_ref y la vista board sembrada. Para eso importa MODEL_REFS y busca data/views/board.md, y el refactor de capas los movió (deskops.bootstrap.MODEL_REFS -> deskops.core.models.registry, deskops.paths -> deskops.core.paths): las pruebas de specIR rompieron sin aviso. Pedido: una puerta pública estable, por ejemplo deskops como paquete de sldb (PackageDeclaration en el entry point sldb.plugins, como specIR, para que sldb stores install-package deskops siembre modelos y vistas), o al menos MODEL_REFS y la ruta de las vistas reexportados en deskops/__init__. specIR tiene hoy un try/except entre las dos rutas.
