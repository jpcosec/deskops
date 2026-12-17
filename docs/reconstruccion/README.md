# deskops: especificación para reconstruirlo

Este documento describe **qué es y qué hace deskops**, con el detalle necesario para construirlo de nuevo sin
leer su código. No describe cómo está implementado. Su uso es decidir si la reconstrucción va **sobre sldb** o
**desde cero**; la página [plataforma.md](plataforma.md) separa lo que pone deskops de lo que hoy le pone sldb.

El inventario salió de **specIR** (`specir extract dependencies` y `specir extract python-cli` sobre el repo, en un
store aparte), de los datos que deskops ya declara (sus 24 modelos registrados, su grafo de ciclo de vida y la
clasificación de sus 136 comandos) y de recorrer un desk vacío de punta a punta. Al final de esta página está cómo regenerarlo.

## Páginas

| Página | Contesta |
|---|---|
| [formato.md](formato.md) | Cómo queda todo en disco: carpetas, documentos, lenguaje de reglas, hashes, commits, despacho, configuración. |
| [modelo.md](modelo.md) | Qué cosas existen en un desk, qué campos tienen y qué reglas cumplen. |
| [ciclo-de-vida.md](ciclo-de-vida.md) | Por dónde pasa una tarea, qué la deja avanzar y qué la deja cerrarse. |
| [operaciones.md](operaciones.md) | Qué se puede hacer, agrupado por intención, con entradas, efectos y errores. |
| [superficies.md](superficies.md) | Por dónde se usa: CLI, MCP, vistas para una UI y skill para agentes. |
| [integraciones.md](integraciones.md) | Con qué habla hacia afuera: git, agentes, otros repos, la cola de la máquina. |
| [plataforma.md](plataforma.md) | Qué necesita de la plataforma de documentos: lo que hoy da sldb. |
| [componentes.md](componentes.md) | En qué responsabilidades se parte y qué puede depender de qué. |
| [principios.md](principios.md) | Los siete principios de JP (2026-12-16) que gobiernan el rediseño. |
| [a-specir.md](a-specir.md) | Qué pasa a specIR (conocimiento estable) y qué conserva deskops. |
| [codigo.md](codigo.md) | Qué código se reutiliza, qué se borra y qué se pide a sldb. |
| [spec-recuperado.md](spec-recuperado.md) | El spec recuperado desde los átomos y los docs. |

## Qué es

deskops es la **capa de orquestación y workflow** de un repositorio. El conocimiento estable (átomos, ADR, specs)
es de specIR; deskops es dueño del **conocimiento transitorio** (pills, comentarios, decisiones livianas,
preguntas a una persona), que termina borrado o fluye a specIR y al código. Ver [a-specir.md](a-specir.md).

Es un **sistema de flujo de trabajo para un repositorio**, pensado para que personas y agentes de IA
trabajen sobre el mismo repo sin perder el hilo. Vive **dentro del repo**, en una carpeta `desk/` de documentos
Markdown con frontmatter, versionada con git junto al código. Todo lo que se planea o se decide mientras se trabaja
queda escrito ahí como documentos tipados. Hay tres clases: de declaración (el workflow), de ejecución (el
trabajo, que termina borrado) y generados o compuestos.

El problema que resuelve: un agente que arranca sin contexto no sabe qué hacer, qué ya se decidió ni cuándo algo
está terminado. deskops lo resuelve con tres ideas:

1. **El trabajo es una tarea autocontenida.** Una tarea trae su objetivo, alcance, camino de implementación,
   criterio de terminado, validación y el contexto que necesita (pills, átomos, archivos). Un agente nuevo la lee
   sola y puede ejecutarla.
2. **Una tarea avanza por un grafo con compuertas.** No se "marca como hecha": pasa de ejecución a pruebas y de
   pruebas a cierre solo si se cumplen reglas declaradas. Para cerrarse muestra la evidencia que declaró al crearse
   (tests, commit, documento, URL externa…), y el cierre es un commit propio.
3. **El conocimiento se separa por duración.** Lo que solo sirve para una tarea es una *pill*, un documento de
   ejecución. Lo que queda (átomos, specs) es de specIR: al cerrar la tarea, lo estable de la pill fluye a un
   átomo o al código y la pill se borra. Nada queda como legacy.

Sobre eso suma: revisiones "en frío" con un modelo barato antes de ejecutar, despacho de agentes ejecutores y
testers, mensajería entre los desks de distintos repos, un registro de repos de un ecosistema, una cola de
trabajos de la máquina, vistas para una UI y un MCP para agentes.

## Para quién

- **El dueño del repo** (humano): decide, crea tareas, aprueba decisiones (recibos `owner`) y cierra fases.
- **El coordinador** (humano o agente): ordena el board, despacha ejecutores y testers, integra.
- **Ejecutores y testers** (agentes): reciben una tarea, la implementan o la prueban y devuelven evidencia.
- **Revisores en frío** (modelos baratos y aislados): leen una tarea sin otro contexto y dicen si se entiende.
- **Otros repos del ecosistema**: se mandan notas y consultan quién es dueño de qué.

## Glosario

| Término | Significado |
|---|---|
| **desk** | La carpeta `desk/` de un repo y todo lo que contiene: tareas, board, ritos, pills, inbox, cajón, roles. |
| **tarea** | Unidad de trabajo autocontenida con tipo, compuertas y evidencia de cierre. |
| **tipo de tarea** | code, debug, refactor, docs, decision, external, aggregate. Fija qué la activa y qué la cierra. |
| **rito** | Un nodo del ciclo de vida (ejecución, pruebas, cierre) o un procedimiento repetible (fase, revisión de contexto, triage del cajón). Dice para qué sirve, cuándo empieza, sus pasos y cuándo terminó. |
| **compuerta (gate)** | Regla que debe cumplirse para activar una tarea o para tomar una transición. |
| **recibo** | Documento que registra una revisión o una evidencia (preflight, bundle, reproduction, goldens, owner, evidence) con su veredicto. Es lo que las compuertas consultan. |
| **evidencia de cierre** | Lo que la tarea declara al crearse que va a mostrar para cerrarse: tests, commit, atom, materialization, document, external. |
| **fase** | Capa horizontal del grafo de dependencias: tareas listas a la vez que no se pisan. |
| **board** | La superficie de ruteo: declara las fases y las pills y ritos que valen para todo el desk. |
| **pill** | Contexto transitorio que una tarea necesita para ejecutarse bien (qué, por qué, cuándo, dónde, cómo, cómo no). |
| **átomo, ADR, protoátomo, crossroad** | Conocimiento estable: son de specIR (ver [a-specir.md](a-specir.md)). Una pill que se estabiliza "se gradúa" a un átomo de specIR o al código, y se borra. |
| **clases de documento** | Declaración (workflow), ejecución (trabajo, termina borrado) y generado o compuesto. |
| **inbox** | Notas entrantes, de otro repo o del sistema: unclear, suggestion o alert. |
| **cajón (drawer)** | Trabajo diferido o suelto, sin forma de tarea. De ahí se escribe una tarea completa. |
| **run** | Un intento supervisado de un agente sobre una tarea. |
| **rol / perfil de runtime** | Qué agente se lanza (prompt, modelo, herramientas) y cómo se traduce a los flags de cada binario de agente. |
| **registro de repos** | La lista de repos de un ecosistema, con qué rutas y temas es dueño cada uno. |

## Cómo se regeneró el inventario

```bash
sldb stores init --path /tmp/deskops-rea
specir-install --store /tmp/deskops-rea/.sldb
specir extract dependencies <repo>/deskops --store /tmp/deskops-rea/.sldb \
  --path core --path ops --path operations --path runtime --path surfaces --path models --path testing
specir extract python-cli <repo> --store /tmp/deskops-rea/.sldb --path deskops
```

Resultado: 7 piezas, 102 modelos de dominio y 1 `desconocido` (specIR no ve los comandos de un CLI que se arma
desde una tabla). Los comandos se completaron desde la clasificación del CLI que deskops ya declara, y los
contratos de los modelos desde su esquema. Lo que specIR no extrajo se le pidió en su inbox.
