---
sldb:
  by: agent
  at: '2026-12-17T17:32:29Z'
  authority: generated
  via: save_document_payload
id: task-r7-deskops2-delega-el-despacho-de-agentes-a-scion-y-paseo
status: draft
summary: ''
tags: []
current_node: ritual-execution
history: []
references: []
depends_on:
- task-r4-operaciones-del-flujo-en-deskops2-crear-editar-avanzar-revisar-y-cerrar
pills: []
files: []
pointers: []
task_type: task.code
inherits_from: []
inherit_acceptance_context: false
atoms: []
from_drawer: desk/drawer/plans/reescritura-deskops/README.md
---

# R7 deskops2: el despacho cabe en 500 líneas

## Rationale

_Explain why this task exists or the business driver behind it._

El despacho es solo preparar y registrar el run; lanzar y supervisar es del runtime. 536 líneas para eso es más de lo necesario y la meta del plan de reescritura es 500.

## Goal

_Describe the concrete result this task must produce._

deskops/deskops2/operations/despacho.py baja de 536 a 500 líneas o menos (medido con wc -l) sin cambiar su comportamiento: las operaciones dispatch prepare, dispatch start, dispatch status, runs register y runs list siguen pasando sus tests. El contrato con el runtime ya está escrito en docs/reconstruccion/integraciones.md (sección 'Contrato entre deskops y el runtime') y ya está implementado; esta tarea no lo cambia.

## Scope

_State what is in scope and what is out of scope._

Dentro: deskops2/operations/despacho.py, y agregar a deskops2/operations/_comun.py la función _now() -> str copiada tal cual de despacho.py (misma firma y conducta). Fuera: cambiar el nombre, los parámetros o el resultado de las operaciones dispatch_prepare, dispatch_start, dispatch_status, runs_register y runs_list; cambiar qué archivos se escriben en runs/subagents/<run>/ o su contenido; tocar tests u otros archivos; el lado del runtime (scion, paseo). La única comprobación de conducta son los 2 tests de tests/deskops2/test_runtime_contrato.py; no hay que correr otros.

## Implementation Path

_Outline the expected implementation route or affected surface._

1. Línea base ya guardada: runs/goldens/r7-antes.txt dice '2 passed'. 2. Cambios, en este orden, midiendo con wc -l después de cada uno hasta llegar a 500: (a) borrar _git y _slug locales de despacho.py e importarlos de ._comun. Son idénticos: _git de _comun corre el mismo subprocess.run con check=False; _slug de _comun usa la misma expresión re.sub(r'[^a-z0-9]+', '-', text.lower()).strip('-') y devuelve el segundo argumento si queda vacío, así que las llamadas pasan a _slug(texto, 'agent'). (b) mover _now a _comun.py (ver Scope) e importarlo. (c) _git_repo se usa una sola vez: escribirlo en línea dentro de _commit. (d) _prompt solo se llama desde dispatch_prepare en este mismo archivo: cambiar sus 10 parámetros por un solo dict cuyas claves son exactamente los nombres de esos 10 parámetros, y armar ese dict en dispatch_prepare. (e) en dispatch_prepare sacar a una función _request(...) el armado del dict que se escribe en request.json. 3. Correr la Validation: pytest debe decir '2 passed', igual que r7-antes.txt.

## Validation

_List the checks required before this task can close._

- PYTHONPATH=. python -m pytest -q tests/deskops2/test_runtime_contrato.py
- wc -l deskops2/operations/despacho.py

## Done When

_Name the observable condition that makes the task complete._

wc -l deskops2/operations/despacho.py da 500 o menos, y el resumen de pytest de tests/deskops2/test_runtime_contrato.py es igual al guardado en runs/goldens/r7-antes.txt.
