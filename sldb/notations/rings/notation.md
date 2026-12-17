---
id: rings
name: rings
diagram_type: rings
level: instances
projection: all
layout:
  kind: graph
  style: rings
  ring_field: extensions.anillo
  ring_order:
  - - 0a
    - 0b
  - '1'
  - '2'
  - '3'
markers: []
encodings:
- field: extensions.clase
  property: shape
  map:
    estructura: circle
    operación: box
    mecanismo: diamond
    adaptador: rounded-box
- field: extensions.quien
  property: fill
  map:
    núcleo: backend-fill
    base: auth-fill
    librería: queue-fill
    puerta: storage-fill
- field: extensions.quien
  property: stroke
  map:
    núcleo: backend-stroke
    base: auth-stroke
    librería: queue-stroke
    puerta: storage-stroke
- field: extensions.estado
  property: stroke_style
  map:
    decidido: solid
    lectura: dashed
    abierto: open
glyphs:
- GlyphDoc:rings.pieza
links:
- LinkDoc:rings.depends-on
palette: PaletteDoc:default
---

# Anillos concentricos por ejes

## Description