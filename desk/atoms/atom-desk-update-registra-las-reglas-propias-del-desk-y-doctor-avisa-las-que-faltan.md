---
sldb:
  by: agent
  at: '2026-12-25T06:45:26Z'
  authority: generated
  via: create_document
id: atom-desk-update-registra-las-reglas-propias-del-desk-y-doctor-avisa-las-que-faltan
title: desk update registra las reglas propias del desk y doctor avisa las que faltan
five_wh_one_plus: what
tags:
- system:deskops
pointers: []
---

# desk update registra las reglas propias del desk y doctor avisa las que faltan

## Answer

Una regla propia del desk es un archivo desk/lifecycle/rule-*.md sin documento registrado en su ruta: ninguna puerta la evalua. deskops desk update la lista en divergences, con --apply la registra como RuleDoc con el nombre del archivo sin tocar su contenido, y deskops doctor emite una alert por cada una. La marca de diseno aprobado es un recibo de kind owner sobre la tarea, exigido por una regla asi; se ancla al contrato de la tarea, no a archivos de declaracion.
