---
sldb:
  by: agent
  at: '2026-12-25T05:45:00Z'
  authority: generated
  via: create_document
id: task-el-encierro-del-ejecutor-se-declara-en-el-perfil-de-runtime-y-lo-impone-el-runtime
status: deferred
summary: ''
tags: []
current_node: ''
history: []
references:
- desk/inbox/20261225-023714-suggestion-huecos-de-deskops-para-el-flujo-polylith-antonia-lab-desde-el-acta-25.md
depends_on: []
pills: []
files: []
pointers: []
task_type: task.decision
inherits_from: []
inherit_acceptance_context: false
atoms: []
---

# El encierro del ejecutor se declara en el perfil de runtime y lo impone el runtime

## Rationale

_Explain why this task exists or the business driver behind it._

Hueco 6. deskops prepara el despacho pero no lanza al agente: un campo de rutas o red en RoleDoc no lo haría cumplir nadie. Hoy RuntimeProfileDoc.binary y extra_args pueden apuntar a un envoltorio (juguete/encerrar.py, Landlock) en los lanzadores que usan el perfil. El mecanismo mínimo está abierto en patron/gobernanza.md. Relacionada: la tarea diferida de dispatch start con volumes propios.

Respuesta de la sesión de diseño (25-12, diseno/concilio/entradas/diseno-respuesta-a-deskops.md y acta-26). El nivel mínimo está decidido (decisión 6): el ejecutor solo escribe en su worktree y lo impone el runtime; lectura y red quedan abiertas; con secretos o datos de clientes corre en contenedor sin acceso a ellos. Va en el perfil de runtime, no en RoleDoc. No se abre trabajo hasta el piloto en el repo real.

## Goal

_Describe the concrete result this task must produce._

Elegido el mecanismo, declarar el encierro en el perfil y que dispatch prepare se niegue si el rol lo pide y el perfil no lo da.

## Scope

_State what is in scope and what is out of scope._

Entra: la declaración y la negativa. Sale: campos sin quien los imponga en RoleDoc.

## Implementation Path

_Outline the expected implementation route or affected surface._

Espera la decisión del nivel mínimo de confinamiento.

## Validation

_List the checks required before this task can close._

- Revisión humana de JP.

## Done When

_Name the observable condition that makes the task complete._

Existe la tarea derivada o se descarta.
