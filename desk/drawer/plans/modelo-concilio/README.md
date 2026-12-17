# Modelo de deskops: conclusiones del concilio (2026-12-16)

Tres agentes (claude, codex y agy) revisaron si el modelo de deskops2 es el adecuado. Midieron los cinco desks que usan deskops (deskops, sldb, specir, graph_ui y mepu) sobre sus documentos y su historia de git.

## Diagnóstico
- deskops2 copió las 26 clases del paquete viejo sin quitar ninguna clase ni campo: se achicó el código, no el modelo.
- De 1.555 tareas cerradas, el 69,5% nunca salió del primer nodo (`ritual-execution`) y solo el 4,3% recorrió el camino completo. El 70% de los cierres son `resolved-by` o `superseded`: se cierran después del hecho.
- Campos vacíos en todos los desks: `pointers` (0 de 883), `conversation_ref` (0 de 752), `BoardDoc.phases` (0 de 6), `Task.phase` (0 de 72), `owns_paths` y `owns_topics` (0 de 27).
- Modelos sin uso: StepDoc, DeskFAQDoc y ProtoAtomDoc (0 documentos), CrossroadDoc (1).
- RunDoc: 570 de 629 corridas quedaron `in_progress` para siempre.
- mepu guarda preguntas al humano en archivos sueltos porque no hay un tipo para eso.
- Lo que sí funciona: los átomos (197 citados desde código) y el preflight (rechazó 91 tareas mal planteadas).

## Consenso
1. Inbox, decisión y comentario siguen siendo tipos distintos; la UI los junta en una pantalla Atención.
2. Una sola Tarea con `kind` y la política por tipo como dato, sin las 7 subclases. Relación `parent` para los agregados.
3. Una persona puede tomar y cerrar una tarea sin recibos de un agente; cerrar después del hecho es un camino normal.
4. Pregunta al humano como tipo propio: pregunta, opciones, qué bloquea, respuesta, quién y cuándo.
5. Quién decide tiene un campo propio (`actor` es el repo y `engine` el motor).
6. Validación por nivel y presupuesto de tiempo; el encargo del ejecutor se arma desde el contrato de la tarea.
7. Las reglas de cierre se evalúan en un solo lugar para Board, Tarea, encargo y cierre.
8. Run con estado real: preparado, corriendo, esperando, trabado, terminado.
9. Se podan las clases y los campos muertos.
10. Evidencia: se calcula al trabajar y al cerrar queda una sola verificación en los trailers del commit (contrato, hechos y resultado), no un ReviewDoc por cada prueba.
11. Pills se funden con los átomos como regla aplicable (`applies_when`, `avoid`). Su uso cayó del 57% de las tareas en octubre a 0% en diciembre.
12. MaterializationContractDoc se conserva, porque specir lo lee (`CapabilityDoc --accepted_by-->`), pero deja de ser obligatorio al cerrar código: el 82% de los de deskops y sldb apunta a archivos que no existen.
13. Fases sin pantalla propia: el agregado tiene en su detalle la acción de validación integrada (hijas, resultado, duración, quién aprobó).
14. UI: inicio en Atención; del inbox al cajón y a la tarea sin copiar comandos; avanzar y cerrar a mano; Revisión y Flujo salen del menú.
15. Migración sin romper consumidores: los imports viejos (`deskops.models:*`, `deskops.core.models:*`) siguen funcionando y se migra repo por repo con `sldb stores check`.

## Abierto, para JP
Preflight al despachar un agente. Agy: obligatorio para `code`, `debug`, `refactor` y `macro`; opcional para `docs`, `external` y `decision`; con salida `--no-preflight --reason`. Codex: además, reusar un preflight vigente si rol, alcance y versión son los mismos. Las dos posturas son compatibles.
