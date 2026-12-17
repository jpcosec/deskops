# Componentes

deskops se parte en **tres responsabilidades**, y hay una regla de dependencias entre ellas que se puede
verificar automáticamente. Son responsabilidades, no una propuesta de carpetas.

```mermaid
flowchart TB
  subgraph uso[Uso]
    S[Superficies<br/>CLI, MCP, vistas, skill]
    F[Fachada de operaciones<br/>una por verbo]
    R[Adaptadores del mundo<br/>git, agentes, terminal, cola]
  end
  subgraph om[Operación y mantenimiento]
    O[Salud, inicialización, migraciones,<br/>registro de repos, grafo, tests dirigidos]
  end
  subgraph nucleo[Núcleo]
    N[Modelos, ciclo de vida, compuertas,<br/>cierre, recibos, vistas del núcleo]
  end
  P[(Plataforma de documentos<br/>hoy sldb)]
  S --> F
  F --> N
  F --> O
  F --> R
  O --> N
  O --> R
  R --> N
  N --> P
  O --> P
  R --> P
```

| Componente | Responsabilidad | Puede depender de | No puede |
|---|---|---|---|
| **Núcleo** | El modelo del flujo como datos (el conocimiento estable no está aquí: es de specIR): los tipos, el ciclo de vida, las compuertas, la verificación de la evidencia, los recibos y las vistas que se arman solo con datos (tarjeta, board, prompt de tarea, "qué sigue"). | La plataforma. | Ejecutar procesos, tocar git, lanzar agentes, imprimir ayuda. Los efectos le llegan inyectados. |
| **Operación y mantenimiento** | Que el desk esté sano y coherente con el código: doctor, bootstrap, inicialización desde la declaración del sistema, migraciones, registro de repos, chequeos del grafo, tests dirigidos. | El núcleo, los adaptadores y la plataforma. | Depender de las superficies. |
| **Fachada de operaciones** | Una operación por verbo. No tiene lógica: arma los argumentos y delega en el dueño. Es la única puerta de las superficies. | Todo lo de abajo. | Contener reglas. |
| **Adaptadores** | Lo que toca el mundo: git, los runtimes de agentes, el multiplexor de terminal, la cola, el despacho y la cosecha. | El núcleo y la plataforma. | Decidir reglas del flujo. |
| **Superficies** | CLI, MCP, vistas y skill. | La fachada. | Saltarse la fachada o tener reglas propias. |

**Contenido del sistema** (no es código): la declaración de la estructura inicial de un desk, el grafo del ciclo
de vida, las reglas de activación y de cierre, las plantillas de documentos y las vistas. Se instalan en cada
desk y una actualización las restaura.

**Arnés de pruebas público:** lo usan otros repos para declarar suites en otros lenguajes como evidencia de
tests.

**Regla con la plataforma:** solo se usa su API pública. Que no se importe nada interno se verifica con un
test.

## Lo que extrajo specIR

`specir extract dependencies` (specIR 946355c en adelante) encontró las 7 piezas del paquete: núcleo,
operación, fachada, adaptadores, superficies, un paquete de compatibilidad (que se borra en el corte, ver
[codigo.md](codigo.md)) y la entrada del programa. Las 10 aristas que
extrajo de los imports coinciden con el contrato de capas de arriba:

| Pieza | Depende de |
|---|---|
| entrada del programa | superficies |
| superficies | fachada, núcleo |
| fachada | núcleo, operación, adaptadores |
| operación | núcleo, adaptadores |
| adaptadores | núcleo |
| compatibilidad | núcleo |

La única diferencia con el diagrama es que las superficies leen tipos del núcleo directamente (para el render),
además de pasar por la fachada. Ninguna pieza depende de una capa de más arriba.

Para regenerarlo: `specir extract dependencies <paquete> --store <store aparte>` y
`sldb notations from-graph --store <store> --model PieceDoc --relation depends_on --drop-isolated`.

`specir extract python-cli` encontró 102 modelos de dominio. Entre ellos están los tipos de documento (varios pasan a specIR o se borran); el
resto son resultados internos de operaciones (reportes, resultados de crear o fusionar) que no hacen falta para
reconstruir el sistema. No encontró los comandos, porque el CLI se arma desde una tabla.
