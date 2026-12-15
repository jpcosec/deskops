"""La superficie MCP de deskops como dato: qué comandos del CLI cubre el MCP y cuáles no.

``MCP_SURFACE`` mapea cada comando hoja del CLI (``" ".join(command.path)`` de
``deskops.surfaces.cli.registry.command_registry()``) a ``(herramientas, motivo)``:

- uso diario (a): ``herramientas`` nombra la(s) herramienta(s) MCP que lo cubren
  (una herramienta puede cubrir un comando alias, y un comando puede tener dos
  herramientas — ``dispatch start`` se cubre con el prompt sin lanzar y con el
  lanzamiento); el motivo va vacío.
- administración/instalación (b): ``herramientas`` es ``()`` y el motivo dice
  por qué queda fuera (bootstrap/init/materializadores/migraciones/registro de
  repos/config de máquina/proceso…).

Las herramientas de sonda (``MCP_PROBE_TOOLS``) no corresponden a ningún comando:
son el contrato histórico de la extensión. ``tests/surfaces/test_mcp_cli_contract.py``
impide que CLI y MCP se separen: un comando nuevo sin clasificar, una
herramienta diaria sin registrar o una registrada sin comando hacen fallar el test.
"""

from __future__ import annotations

#: Herramientas de sonda heredadas de la extensión original (sin comando CLI).
MCP_PROBE_TOOLS: tuple[str, ...] = ("deskops_probe_ping", "deskops_probe_models")

#: (herramientas MCP, motivo si es administración) por comando hoja del CLI.
MCP_SURFACE: dict[str, tuple[tuple[str, ...], str]] = {
    "about": ((), "ayuda de primera-uso: texto fijo, no una operación sobre el desk"),
    "config set": ((), "configuración local de la máquina (desk/config.local.json)"),
    "doctor": (("deskops_doctor",), ""),
    "status": (("deskops_doctor",), ""),
    "faq": ((), "ayuda de primera-uso: consulta documentación, no el desk"),
    "bootstrap": ((), "instalación: registra los modelos en el store global antes de que exista un desk"),
    "init": ((), "instalación: crea el store y el scaffold antes de que exista un desk servible"),
    "mcp install": ((), "instalación: registra este mismo servidor MCP en el cliente"),
    "skill build": ((), "administración: regenera la referencia CLI de la skill desde el parser"),
    "message send": (("deskops_message_send",), ""),
    "message wake": (("deskops_message_wake",), ""),
    "message list": (("deskops_message_list",), ""),
    "message read": (("deskops_message_read",), ""),
    "message ack": (("deskops_message_ack",), ""),
    "queue add": (("deskops_queue_add",), ""),
    "queue run": ((), "proceso: ejecuta jobs pesados del host hasta vaciar la cola"),
    "queue job set": ((), "configuración de jobs en desk/config.json"),
    "queue list": (("deskops_queue_list",), ""),
    "dispatch start": (("deskops_dispatch_prompt", "deskops_dispatch_start"), ""),
    "dispatch reap": (("deskops_dispatch_reap",), ""),
    "runs register": (("deskops_runs_register",), ""),
    "runs list": (("deskops_runs_list",), ""),
    "test targeted": ((), "proceso: corre la suite afectada y deja recibo; es el pre-vuelo local de CI"),
    "integrate": ((), "proceso: corre gates en copia limpia e integra/pushea ramas"),
    "review node": (("deskops_review_node",), ""),
    "review doc": (("deskops_review_doc",), ""),
    "review preflight": (("deskops_review_preflight",), ""),
    "review bundle": (("deskops_review_bundle",), ""),
    "review status": (("deskops_review_status",), ""),
    "review dispose": (("deskops_review_dispose",), ""),
    "review record": (("deskops_review_record",), ""),
    "promote inbox-to-drawer-task": (("deskops_promote_inbox_to_drawer_task",), ""),
    "drawer remove": (("deskops_drawer_remove",), ""),
    "retire": (("deskops_retire",), ""),
    "issue close": (("deskops_issue_close",), ""),
    "issue list": (("deskops_issue_list",), ""),
    "add task": (("deskops_add_task",), ""),
    "add pill": (("deskops_add_pill",), ""),
    "add ritual": (("deskops_add_ritual",), ""),
    "add board": (("deskops_add_board",), ""),
    "add atom": (("deskops_add_atom",), ""),
    "add materialization": ((), "materializadores: contratos de materialización, configuración del desk"),
    "add repository": ((), "registro de repos: el alta canónica es `repo register`"),
    "add inbox-note": (("deskops_add_inbox_note",), ""),
    "add faq-doc": ((), "documentación de ayuda versionada, no uso diario sobre el desk"),
    "add step": (("deskops_add_step",), ""),
    "add role": ((), "configuración: roles de runtime, no trabajo diario"),
    "add runtime-profile": ((), "configuración: perfiles de runtime, no trabajo diario"),
    "edit task": (("deskops_edit_task",), ""),
    "edit pill": (("deskops_edit_pill",), ""),
    "edit ritual": (("deskops_edit_ritual",), ""),
    "edit board": (("deskops_edit_board",), ""),
    "edit atom": (("deskops_edit_atom",), ""),
    "edit materialization": ((), "materializadores: contratos de materialización, configuración del desk"),
    "edit repository": ((), "registro de repos: identidad canónica del ecosistema"),
    "edit review": ((), "los recibos de revisión se escriben vía `review record`/`dispose`, no editando a mano"),
    "edit inbox-note": (("deskops_edit_inbox_note",), ""),
    "edit faq-doc": ((), "documentación de ayuda versionada, no uso diario sobre el desk"),
    "edit step": (("deskops_edit_step",), ""),
    "edit role": ((), "configuración: roles de runtime, no trabajo diario"),
    "edit runtime-profile": ((), "configuración: perfiles de runtime, no trabajo diario"),
    "bind pill": (("deskops_bind_pill",), ""),
    "next": (("deskops_next",), ""),
    "list tasks": (("deskops_list_tasks",), ""),
    "list pills": (("deskops_list_pills",), ""),
    "list rituals": (("deskops_list_rituals",), ""),
    "list boards": (("deskops_list_boards",), ""),
    "list atoms": (("deskops_list_atoms",), ""),
    "list materializations": ((), "materializadores: contratos de materialización, configuración del desk"),
    "list repositories": ((), "registro de repos: identidad canónica del ecosistema"),
    "list reviews": (("deskops_list_reviews",), ""),
    "list inbox-notes": (("deskops_list_inbox_notes",), ""),
    "list faq-docs": ((), "documentación de ayuda versionada, no uso diario sobre el desk"),
    "list steps": (("deskops_list_steps",), ""),
    "list roles": ((), "configuración: roles de runtime, no trabajo diario"),
    "list runtime-profiles": ((), "configuración: perfiles de runtime, no trabajo diario"),
    "show task": (("deskops_show_task",), ""),
    "show pill": (("deskops_show_pill",), ""),
    "show ritual": (("deskops_show_ritual",), ""),
    "show board": (("deskops_show_board",), ""),
    "show atom": (("deskops_show_atom",), ""),
    "show materialization": ((), "materializadores: contratos de materialización, configuración del desk"),
    "show repository": ((), "registro de repos: identidad canónica del ecosistema"),
    "show review": (("deskops_show_review",), ""),
    "show inbox-note": (("deskops_show_inbox_note",), ""),
    "show faq-doc": ((), "documentación de ayuda versionada, no uso diario sobre el desk"),
    "show step": (("deskops_show_step",), ""),
    "show role": ((), "configuración: roles de runtime, no trabajo diario"),
    "show runtime-profile": ((), "configuración: perfiles de runtime, no trabajo diario"),
    "advance task": (("deskops_advance",), ""),
    "repo register": ((), "registro de repos en el registro del ecosistema"),
    "repo whoami": ((), "registro de repos: identidad canónica de la máquina"),
    "owner": ((), "registro de repos: consulta al registro del ecosistema, no al desk"),
    "repo remove": ((), "registro de repos en el registro del ecosistema"),
    "desk install": ((), "instalación: scaffold del desk en un repo nuevo"),
    "desk migrate": ((), "migración: adopción de un desk legacy al layout vigente"),
    "desk replace": (("deskops_desk_replace",), ""),
    "desk update": ((), "migración/mantenimiento: repara divergencias del desk contra sus modelos y store"),
    "atoms add-namespace": ((), "administración del store: declara namespaces de tags"),
    "atoms list": (("deskops_list_atoms",), ""),
    "atoms reorganize": ((), "mantenimiento: mueve átomos en masa a carpetas por eje"),
    "atoms show": (("deskops_show_atom",), ""),
    "atoms validate": (("deskops_atoms_validate",), ""),
    "atoms create": (("deskops_atoms_create",), ""),
    "atoms delete": (("deskops_atoms_delete",), ""),
    "atoms merge": (("deskops_atoms_merge",), ""),
    "atoms crossroad": (("deskops_atoms_crossroad",), ""),
    "atoms proto": (("deskops_atoms_proto",), ""),
    "atoms type": (("deskops_atoms_type_protoatom",), ""),
    "atoms tree": (("deskops_atoms_tree",), ""),
    "atoms citations": (("deskops_atoms_citations",), ""),
    "graph build": ((), "proceso: genera el artefacto snapshot del grafo (runtime)"),
    "graph neighbors": (("deskops_graph_neighbors",), ""),
    "graph missing": (("deskops_graph_missing",), ""),
    "graph reflect": ((), "proceso: escribe el informe de auto-reflexión del grafo"),
    "materialize": ((), "materializadores: renderiza documentos fuente a archivos instalados"),
    "tags migrate": ((), "migración: reescribe tags en todos los documentos"),
    "drift check": ((), "materializadores: detecta drift contra lo renderizado/instalado"),
    "closeout commit": (("deskops_closeout_commit",), ""),
    "closeout supersede": (("deskops_closeout_supersede",), ""),
    "closeout defer": (("deskops_closeout_defer",), ""),
    "closeout retire": (("deskops_closeout_retire",), ""),
    "closeout resolved-by": (("deskops_closeout_resolved_by",), ""),
    "closeout verify": (("deskops_closeout_verify",), ""),
    "view board": (("deskops_view_board",), ""),
    "view task": (("deskops_view_task",), ""),
    "view drawer": (("deskops_view_drawer",), ""),
    "view inbox": (("deskops_view_inbox",), ""),
    "view agents": (("deskops_view_agents",), ""),
    "runtime init": ((), "proceso/infraestructura: espacio Herdr del desk"),
    "runtime status": ((), "proceso/infraestructura: espacio Herdr del desk"),
    "runtime attach": ((), "proceso/infraestructura: espacio Herdr del desk"),
    "runtime stop": ((), "proceso/infraestructura: espacio Herdr del desk"),
    "runtime workers": ((), "proceso/infraestructura: agentes Herdr vivos del host"),
    "runtime supervise": ((), "proceso/infraestructura: bloquea esperando el ciclo de un agente Herdr"),
    "runtime template": ((), "materializadores: plantilla de agente Scion desde rol+perfil"),
}


def daily_tools() -> set[str]:
    """Las herramientas que cubren comandos de uso diario (sin las de sonda)."""
    return {tool for tools, _reason in MCP_SURFACE.values() for tool in tools}


def admin_commands() -> dict[str, str]:
    """Comando → motivo de los comandos de administración/instalación (b)."""
    return {command: reason for command, (tools, reason) in MCP_SURFACE.items() if not tools}
