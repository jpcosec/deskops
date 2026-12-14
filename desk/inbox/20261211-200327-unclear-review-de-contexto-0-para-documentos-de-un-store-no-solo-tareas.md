---
# unclear | suggestion | alert
kind: unclear
# e.g., other_repo
sender_project: antonia-lab
# e.g., target_repo
target_project: deskops
# ISO 8601 timestamp
created_at: '2026-12-11T20:03:27'
# open | closed
status: closed
# project identity that acknowledged the note
acknowledged_by: deskops
# ISO 8601 timestamp, set when acknowledged
acknowledged_at: '2026-12-14T17:48:08'
# why the note was acknowledged; empty when no reason was given
ack_reason: ''
# conversation thread/message the note came from, e.g. #hilo/1234
---

# review de contexto 0 para documentos de un store, no solo tareas

_Describe the incoming message with enough evidence to triage._

Pedido genérico (desde antonia-lab): deskops review sirve solo para tareas (preflight, bundle) y nodos de dag. Hace falta revisar en frío un documento cualquiera de un store sldb, p. ej. una página de una wiki de spec: deskops review doc <Modelo:nombre> [--store S] [--compose] que le dé al revisor barato solo el documento compuesto (sldb docs compose) y lo que enlaza a un salto, y devuelva lo mismo que preflight (reformulación, ambigüedades que obligan a inventar, dry-run de qué haría con eso), con recibo, disposición y status que se invalida si el documento cambia. Uso: tests de contexto 0 de una wiki de spec, página por página.
