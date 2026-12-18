---
sldb:
  by: agent
  at: '2026-12-18T00:08:06Z'
  authority: generated
  via: create_document
id: atom-las-vistas-de-deskops-declaran-gates-fases-y-herencia-en-su-viewdoc
title: Las vistas de deskops declaran gates, fases y herencia en su ViewDoc
five_wh_one_plus: how
tags: []
pointers:
- code:deskops2/operations/_vistas_forma.py::_card
---

# Las vistas de deskops declaran gates, fases y herencia en su ViewDoc

## Answer

board y task declaran en su ViewDoc los gates (transitions.gates), las fases del tablero (joins con back_by) y la herencia de pills y átomos (joins over self, con also al tablero). El Python de vistas solo aplana esas entradas y agrega lo que sldb no lee: git, archivos del disco, herdr y el BPMN.
