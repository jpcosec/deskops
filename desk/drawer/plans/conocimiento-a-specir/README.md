# El conocimiento pasa a specIR; deskops queda como orquestación y workflow

Decisión de JP, 2026-12-16: specIR pasa a ser dueño de los specs y de los átomos (la capa de conocimiento), y deskops queda como la capa de orquestación y workflow. sldb sigue siendo el mecanismo de ambos.

## Por qué
- deskops nació como metodología de conocimiento: señales → átomos → specs → docs y diagramas → código y tests → tareas e inbox → de vuelta a los átomos (`docs/knowledge-materialization-model.md`).
- Los specs YAML que formalizaban los átomos se borraron en tres pasos (`afdec7fbe` 16-10, `93cc1943d` 06-11, `2a9d6b768` 12-12), y dos commits (`afdec7fbe`, `7b4e06623`) reescribieron unos 28 átomos para que describieran el código. Desde entonces el código es la fuente de verdad, que es el antipatrón que la propia metodología prohíbe.
- El concilio del mismo día (`desk/drawer/plans/modelo-concilio/README.md`) midió que el modelo de deskops arrastra mucho más de lo que se usa.
- specIR ya modela la capa de contrato (`DomainEntityDoc`, `StateDoc`, `PolicyDoc`, `CapabilityDoc`, `InterfaceScreenDoc`, `ApiOperationDoc`…). Le falta lo de abajo (átomos) y la relación hacia arriba (materializaciones).

## Reparto
specIR, conocimiento y specs:
- knowledge: protoatom, atom (5W1H) y adr, guardrail (el pill de hoy, como regla aplicable), crossroad.
- contract: entity, attribute, state, policy, capability, interface, api, handler, diagram-spec, catalog.
- materialization: átomo → artefacto, con su validación.
- explanation: docs como materializaciones de átomos.

deskops, orquestación y workflow:
- work: task (code, docs, debug, refactor, decision, external, aggregate) y phase.
- signal: inbox-note, comment.
- decision: review (preflight, bundle, owner…), evidence, question (pregunta al humano).
- execution: run, role, runtime-profile.
- registry: repository.

sldb: modelos, store, reglas, grafo, vistas y el DAG semántico donde se declara esta taxonomía (`type.*` con `sldb semantic parent add` y notas SKOS).

## Consecuencia
El spec de deskops (ciclo de vida, compuertas, políticas por tipo de tarea) se escribe con los modelos de specIR dentro del store de deskops. deskops vuelve a tener un spec explícito que lo gobierna. El material para escribirlo es el spec recuperado desde los átomos y los docs.

## Pasos
1. specIR declara los modelos de conocimiento (atom, adr, guardrail, crossroad, protoatom, materialization) con los mismos campos que hoy, y la taxonomía `type.*` en el DAG semántico.
2. deskops deja alias de los imports viejos (`deskops.models:*`, `deskops.core.models:*`) que apuntan a specIR, para no romper los cinco stores consumidores (744 átomos y 1.380 materializaciones).
3. Migración repo por repo con `sldb stores check` y `deskops doctor`: deskops, specir, graph_ui, sldb, mepu.
4. El spec de deskops se escribe en specIR (`StateDoc`, `PolicyDoc`, `DomainEntityDoc`) y el código de deskops pasa a leerlo.
5. Se retiran los alias cuando los cinco stores estén migrados.
