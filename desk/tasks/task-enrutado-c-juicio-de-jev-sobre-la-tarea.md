---
sldb:
  by: agent
  at: '2026-12-24T17:44:13Z'
  authority: generated
  via: save_document_payload
id: task-enrutado-c-juicio-de-jev-sobre-la-tarea
status: ready_for_closeout
summary: ''
tags: []
current_node: ritual-closeout
history:
- task_hands_to_testing
- task_hands_to_closeout
references:
- desk/drawer/plans/enrutado-de-modelos/README.md
- https://docs.typesafe.ai/api.md
- b5267fd3df53650782ce91604c449de1e77993b0
depends_on: []
pills: []
files:
- deskops/enrutado/__init__.py
- deskops/enrutado/juicio.py
- tests/enrutado/test_juicio.py
- tests/fixtures/enrutado/jev-response.json
pointers: []
task_type: task.code
inherits_from: []
inherit_acceptance_context: false
atoms:
- atom-jev-filtra-y-propone-en-deskops-no-reemplaza-las-compuertas-ni-decide-por-jp
---

# Enrutado C: juicio de Jev sobre la dificultad y el tipo de la tarea

## Rationale

_Explain why this task exists or the business driver behind it._

Pieza C del plan desk/drawer/plans/enrutado-de-modelos/README.md (pedido de JP 2026-12-24): la tarea (dificultad y qué se pide) es un criterio de la decisión y lo juzga Jev, no un LLM.

## Goal

_Describe the concrete result this task must produce._

Existe deskops/enrutado/juicio.py con Juicio, estado_de_tarea, cuerpo y juzgar_tarea según el contrato de Implementation Path, con caché y con el camino sin Jev explícito.

## Scope

_State what is in scope and what is out of scope._

Entra: deskops/enrutado/juicio.py (crear deskops/enrutado/__init__.py vacío si no existe), la copia del fixture desk/drawer/plans/enrutado-de-modelos/fixtures/jev-response.json a tests/fixtures/enrutado/jev-response.json (bytes idénticos) y tests/enrutado/test_juicio.py. Sale: catálogo, cuota, decisión, CLI, review, dispatch. Sin dependencias nuevas (urllib).

## Implementation Path

_Outline the expected implementation route or affected surface._

Contrato completo (copiado del plan; no hace falta leer otro archivo). Rutas relativas a la raíz del repo deskops.

1) deskops/enrutado/__init__.py: vacío; crearlo solo si no existe.

2) deskops/enrutado/juicio.py:
- `URL = "https://api.typesafe.ai/v1/systemone"`, `MODELO = "jev-latest"`.
- `CRITERIOS_DIFICULTAD` (lista, en este orden): `"Trivial: un cambio mecánico en uno o dos archivos, sin decisiones"`, `"Rutinaria: cambio localizado que sigue patrones existentes del repo"`, `"Difícil: varios módulos, un contrato o comando nuevo, o decisiones de diseño"`, `"Muy difícil: modelo de datos compartido, migración, varios repos o mucha ambigüedad"`.
- `CRITERIOS_TIPO` (dict): `implementar: "agrega comportamiento nuevo"`, `corregir: "arregla un defecto de comportamiento existente"`, `refactorizar: "reordena código sin cambiar el comportamiento"`, `documentar: "solo documentos o texto"`, `investigar: "averiguar o medir sin cambiar el producto"`, `configurar: "cambia configuración, dependencias o entorno"`.
- `@dataclass class Juicio`: `dificultad: int` (0–3, la clave de mayor probabilidad en `probabilities` del score), `dificultad_score: float | None`, `confianza: float | None`, `tipo: str | None`, `probabilidades: dict` (`{"dificultad": {...}, "tipo": {...}}`), `fuente: str` (`"jev"` o `"sin-jev"`), `motivo: str`, `modelo_jev: str | None` (el campo `model` de la respuesta).
- `estado_de_tarea(task: dict) -> dict`: los campos `title`, `goal`, `scope`, `implementation_path`, `files`, `done_when`, `task_type` de la tarea (faltantes como "" o []).
- `cuerpo(task) -> dict`: `{"model": MODELO, "state": estado_de_tarea(task), "questions": {"dificultad": {"type": "score", "instructions": "¿Qué tan difícil es esta tarea de software para un agente de código?", "criteria": CRITERIOS_DIFICULTAD}, "tipo": {"type": "choice", "instructions": "¿Qué se pide en esta tarea?", "criteria": CRITERIOS_TIPO}}}`.
- `juzgar_tarea(task: dict, *, cache_dir: Path, dificultad_por_defecto: int = 2, enviar=None, key: str | None = None) -> Juicio`. Clave de caché: SHA-256 hex de `json.dumps(estado_de_tarea(task), sort_keys=True, ensure_ascii=False)`; archivo `cache_dir / "jev" / f"{sha}.json"` con la respuesta cruda. Si existe, se usa sin enviar. Si no: key = `key` o `TYPESAFE_API_KEY` del entorno o, si falta, una línea `TYPESAFE_API_KEY=valor` o `export TYPESAFE_API_KEY=valor` de `~/.pi/agent/secrets.env`. Sin key → `Juicio(fuente="sin-jev", dificultad=dificultad_por_defecto, motivo="sin TYPESAFE_API_KEY", resto None/{})`. Con key: `enviar(cuerpo) -> dict` (por defecto POST JSON con urllib, `Authorization: Bearer <key>`, timeout 20). Cualquier `Exception` de `enviar` o una respuesta sin `answers.dificultad` → `fuente="sin-jev"`, dificultad por defecto, motivo con el tipo y texto de la excepción. Solo una respuesta válida se guarda en caché. La key nunca se loguea.
- Forma de la respuesta (real): `{"model": "jev-1.14.0", "answers": {"<nombre>": {"type": "score", "score": 0.0, "confidence": 1.0, "legend": {...}, "probabilities": {"0": 1.0, ...}}, "<nombre>": {"type": "choice", "choice": "docs", "confidence": 0.55, "probabilities": {...}}}, "usage": {...}}`.

3) Fixture: copiar con bytes idénticos desk/drawer/plans/enrutado-de-modelos/fixtures/jev-response.json a tests/fixtures/enrutado/jev-response.json. Ese fixture real usó los nombres de pregunta `difficulty` y `kind`; el test lo lee y, solo en el dict en memoria, renombra `answers.difficulty` → `answers.dificultad` y `answers.kind` → `answers.tipo` sin tocar valores. El archivo no se modifica.

4) tests/enrutado/test_juicio.py:
- `cuerpo` trae model jev-latest, el state con exactamente esos 7 campos, dificultad de tipo score con los 4 criterios en orden y tipo de tipo choice.
- Con `enviar` que devuelve el dict renombrado y `key="x"`: fuente "jev", dificultad 0, modelo_jev "jev-1.14.0" (leído del fixture), tipo = el choice del fixture.
- Segunda llamada con la misma tarea y `enviar` que falla si se llama: sale del caché igual.
- Sin key (`key=None`, monkeypatch.delenv de TYPESAFE_API_KEY, HOME en tmp_path): fuente "sin-jev", dificultad 2, motivo menciona TYPESAFE_API_KEY. Con `enviar` que lanza `TimeoutError("lento")`: fuente "sin-jev" y motivo contiene "TimeoutError".
- Prueba de humo real `test_jev_real`, con `@pytest.mark.skipif` si no hay TYPESAFE_API_KEY en el entorno: tarea `{"title": "Corregir un typo en README.md", "goal": "Arreglar el typo", "files": ["README.md"], "task_type": "task.docs"}`, cache en tmp_path; verifica solo fuente "jev", dificultad entre 0 y 3 y tipo en CRITERIOS_TIPO.

  Decisiones de borde (comunes): desk/drawer/plans/enrutado-de-modelos/ está dentro de este repo deskops (ruta relativa a su raíz). Los tests leen fixtures con `Path(__file__).parent.parent / "fixtures" / "enrutado" / <archivo>`. Las búsquedas de texto distinguen mayúsculas. Toda fecha es datetime con tz UTC e ISO 8601 completo. Los átomos citados en atoms son contexto, no imponen nada más que lo escrito aquí. El parseo de ~/.pi/agent/secrets.env (resuelto con Path.home(), así un HOME de prueba lo cambia): líneas `NOMBRE=valor` o `export NOMBRE=valor`, se ignoran líneas vacías y las que empiezan con `#`, se quitan espacios y comillas simples o dobles envolventes, gana la última ocurrencia; archivo ausente = sin key.

  Decisiones de borde (C): en el camino sin-jev: `dificultad_score=None`, `confianza=None`, `tipo=None`, `probabilidades={}`, `modelo_jev=None`. `dificultad_score` es el campo `score` de la respuesta; `confianza` el `confidence` del score; `dificultad` = int de la clave string con mayor probabilidad (empate: la menor); si `probabilities` falta o la clave no está en 0..3, se usa round(score) acotado a 0..3. `tipo` se guarda tal cual venga el `choice` (o None si falta `answers.tipo`). Respuesta válida = tiene `answers.dificultad` con `probabilities` o `score`; solo esa se cachea. Un caché corrupto (JSON inválido) se ignora y se vuelve a enviar. La clave de caché incluye también MODELO y los criterios: SHA-256 de `json.dumps({"modelo": MODELO, "state": ..., "criterios": [CRITERIOS_DIFICULTAD, CRITERIOS_TIPO]}, sort_keys=True, ensure_ascii=False)`. `cache_dir/"jev"` se crea si no existe. La prueba de humo se salta si TYPESAFE_API_KEY no está en el entorno (no mira secrets.env).

  Decisiones finales (C): la fórmula de caché de 'Decisiones de borde (C)' reemplaza a la del contrato. `answers.dificultad` sin `probabilities` ni `score` es inválida: sin-jev con motivo `respuesta sin dificultad utilizable`. Una respuesta sin `answers.tipo` es válida (tipo None). Un `choice` fuera de CRITERIOS_TIPO se guarda tal cual. Si todas las probabilidades son 0, se usa round(score). secrets.env mal formado = sin key.

## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/enrutado/test_juicio.py
- ruff check deskops/enrutado tests/enrutado

## Done When

_Name the observable condition that makes the task complete._

Pasan todos los comandos de Validation de esta tarea.
