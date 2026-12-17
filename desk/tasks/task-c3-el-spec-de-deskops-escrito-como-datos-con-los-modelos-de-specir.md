---
sldb:
  by: agent
  at: '2026-12-17T14:58:39Z'
  authority: generated
  via: save_document_payload
id: task-c3-el-spec-de-deskops-escrito-como-datos-con-los-modelos-de-specir
status: draft
summary: ''
tags: []
current_node: ritual-execution
history: []
references: []
depends_on: []
pills: []
files: []
pointers: []
task_type: task.docs
inherits_from: []
inherit_acceptance_context: false
atoms: []
from_drawer: desk/drawer/plans/cambio-del-repo/README.md
---

# C3: el spec de deskops escrito como datos con los modelos de specIR

## Rationale

_Explain why this task exists or the business driver behind it._

deskops perdió su spec: el código quedó como única fuente de verdad. Decisión de JP (2026-12-16): el spec de deskops se escribe como datos con los modelos de specIR, en el store de deskops, y gobierna el código.

## Goal

_Describe the concrete result this task must produce._

El store de deskops contiene, como documentos de specIR: un DomainEntityDoc por cada tipo de documento del desk, un StateDoc por cada nodo del ciclo de vida de una tarea y un PolicyDoc por cada tipo de tarea.

## Scope

_State what is in scope and what is out of scope._

Dentro: escribir en desk/spec/ del repo deskops estos documentos, con los modelos de specIR. Fuera: hooks (tarea C7) y código Python.

DomainEntityDoc, uno por tipo de documento, con su clase y, si es de ejecución, cuándo termina borrado:
- Declaración (no se borran): RitualDoc, RoleDoc, RuntimeProfileDoc, RepositoryDoc.
- Ejecución: TaskDoc (se borra en su commit de cierre); ReviewDoc (se borra en el cierre siguiente al de su tarea); RunDoc (se borra al cerrar su tarea); PillDoc (se borra al cerrar la última tarea que lo usa, después de pasar lo durable a código o a un átomo); InboxNoteDoc (se borra al hacerle ack o al convertirse en tarea); comentario (se borra al resolverse); pregunta a una persona (se borra cuando está respondida y su tarea avanza); decisión liviana (se borra al cerrar su tarea). Los tres últimos aún no tienen modelo: su DomainEntityDoc lleva solo nombre, clase y fin de vida; sus campos los define la tarea C6.
- Generado (no se escribe a mano, se recompone): BoardDoc.

StateDoc, uno por nodo del ciclo de vida de una tarea: ritual-execution, ritual-testing, ritual-closeout y closed. Transiciones: ritual-execution → ritual-testing (task_hands_to_testing); ritual-testing → ritual-execution (task_returns_to_execution); ritual-testing → ritual-closeout (task_hands_to_closeout); ritual-closeout → closed (task_completes); desde cualquiera → closed por superseded o resolved-by.

PolicyDoc, uno por tipo de tarea, con lo que pide para activarse y para cerrarse:
- task.code: activa con preflight y bundle; cierra con tests, commit y átomo o materialización.
- task.debug: como task.code, más un recibo de reproducción para activarse.
- task.refactor: como task.code, más un recibo goldens para activarse.
- task.docs, task.decision, task.aggregate: activan con preflight; cierran con commit.
- task.external: activa con preflight; cierra con un URL en references.
Todos los recibos de activación los produce un motor, no una persona.

Precisiones:
- Cada documento es un archivo Markdown en desk/spec/ (por ejemplo desk/spec/entity-taskdoc.md), creado con sldb docs create, que además lo registra en el store .sldb. No hay copia aparte.
- El DomainEntityDoc de BoardDoc sí se escribe a mano y cuenta entre los 13: describe el tipo, aunque cada board se recomponga solo.
- Los tres tipos sin modelo (comentario, pregunta a una persona, decisión liviana) se crean incompletos a propósito: nombre, clase y fin de vida, sin campos.
- Los campos de cada documento son los de su modelo: se leen con sldb models show DomainEntityDoc, StateDoc y PolicyDoc. En DomainEntityDoc, la clase y el fin de vida van en su descripción si el modelo no tiene un campo para eso.

## Implementation Path

_Outline the expected implementation route or affected surface._

["Guardar la salida de sldb stores check en runs/goldens/c3-antes.txt", "Verificar con sldb models list --store .sldb que existen DomainEntityDoc, StateDoc y PolicyDoc; si falta alguno, parar y mandar nota a specir con deskops message send --to specir --kind unclear", "Crear los 13 DomainEntityDoc, los 4 StateDoc y los 7 PolicyDoc del alcance con sldb docs create", "Comparar sldb stores check con runs/goldens/c3-antes.txt"]

## Validation

_List the checks required before this task can close._

- sldb stores check --store .sldb
- sldb find --store .sldb --model DomainEntityDoc --format json (las 13 rutas empiezan con desk/spec/)
- sldb find --store .sldb --model StateDoc --format json (4 rutas en desk/spec/)
- sldb find --store .sldb --model PolicyDoc --format json (7 rutas en desk/spec/)

## Done When

_Name the observable condition that makes the task complete._

sldb find --store .sldb devuelve exactamente 13 DomainEntityDoc, 4 StateDoc y 7 PolicyDoc bajo desk/spec/, con el contenido listado en el alcance, y sldb stores check --store .sldb no muestra ningún error que no estuviera antes de empezar (antes de empezar se guarda su salida en runs/goldens/c3-antes.txt para comparar).
