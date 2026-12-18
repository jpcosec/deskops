---
sldb:
  by: agent
  at: '2026-12-18T12:30:31Z'
  authority: generated
  via: create_document
id: atom-cerrar-una-tarea-con-spec-avisa-a-specir-con-un-cuerpo-yaml-fijo
title: Cerrar una tarea con spec avisa a specIR con un cuerpo YAML fijo
five_wh_one_plus: how
tags:
- system:deskops
- topic:workflow
pointers: []
---

# Cerrar una tarea con spec avisa a specIR con un cuerpo YAML fijo

## Answer

Cuando closeout commit cierra una tarea con referencias spec:<id>, manda al inbox de specIR una nota suggestion titulada 'cerrada: <tarea>' con cuerpo YAML: task, commit (sha del cierre), tests, materializations e implements (ids sin el prefijo). specIR comprueba el commit y los tests y declara en kimun que el elemento quedó verificado. Una referencia spec: vacía o con espacios hace fallar closeout verify; un envío fallido no deshace el cierre, se informa en spec_notice.
