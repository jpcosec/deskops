# Aviso a specIR al cerrar una tarea que implementa un elemento del spec (M6 de specIR)

Contrato acordado con specIR (nota 20261217-204248, 17-12):

- Una tarea nombra en `references` los elementos del spec que implementa como `spec:<id>` (id del elemento en kimun).
- Al cerrarse con `closeout commit` (o `resolved-by`), si tiene al menos un `spec:<id>`, deskops manda una nota al inbox de specIR:
  `message send --to specir --kind suggestion`, título `implementa: <id>[, <id>…]`, cuerpo con la tarea, el sha del commit de cierre y la lista de elementos. Una nota por cierre.
- specIR comprueba y avanza el estado del elemento. deskops no escribe en kimun ni decide el estado.
- `spec:<id>` es una referencia externa: no cuenta como evidencia de cierre y no debe salir como referencia rota en el store.
- Cuando existan los hooks declarados por tipo (principios §3, C6), este aviso pasa a ser un hook del cierre declarado como dato.
