---
sldb:
  by: agent
  at: '2026-12-24T17:44:45Z'
  authority: generated
  via: save_document_payload
id: task-enrutado-a-catalogo-de-modelos-desde-openrouter-y-pi
status: ready_for_closeout
summary: ''
tags: []
current_node: ritual-closeout
history:
- task_hands_to_testing
- task_hands_to_closeout
references:
- desk/drawer/plans/enrutado-de-modelos/README.md
- c7ac9e96a4cc81a8f44e2ccd328781f0ad1b4135
depends_on: []
pills: []
files:
- deskops/enrutado/__init__.py
- deskops/enrutado/catalogo.py
- tests/enrutado/test_catalogo.py
- tests/fixtures/enrutado/openrouter-models.json
- tests/fixtures/enrutado/pi-list-models.txt
pointers: []
task_type: task.code
inherits_from: []
inherit_acceptance_context: false
atoms:
- atom-workflow-role-model-routing
---

# Enrutado A: catálogo de modelos desde OpenRouter y el inventario de pi

## Rationale

_Explain why this task exists or the business driver behind it._

Pieza A del plan desk/drawer/plans/enrutado-de-modelos/README.md (pedido de JP 2026-12-24): la decisión de modelo por rol necesita precio y fuerza de cada modelo y la lista de modelos que pi puede correr.

## Goal

_Describe the concrete result this task must produce._

Existe deskops/enrutado/catalogo.py con CatalogoNoDisponible, ModeloOR, Catalogo, cargar_catalogo, listar_pi, inventario_pi, VENDOR y mapear según el contrato de Implementation Path, probado con fixtures reales.

## Scope

_State what is in scope and what is out of scope._

Entra: el paquete deskops/enrutado/ (crear deskops/enrutado/__init__.py vacío si no existe), el módulo catalogo.py, la copia de los fixtures desk/drawer/plans/enrutado-de-modelos/fixtures/openrouter-models.json y pi-list-models.txt a tests/fixtures/enrutado/ (bytes idénticos), y tests/enrutado/test_catalogo.py. Sale: cuota, Jev, la decisión, la CLI, review y dispatch (son las tareas B, C y D). No se agregan dependencias a pyproject.toml: HTTP con urllib.request de la biblioteca estándar.

## Implementation Path

_Outline the expected implementation route or affected surface._

Contrato completo (copiado del plan; no hace falta leer otro archivo). Rutas relativas a la raíz del repo deskops.

1) deskops/enrutado/__init__.py: vacío; crearlo solo si no existe.

2) deskops/enrutado/catalogo.py:
- `URL_MODELOS = "https://openrouter.ai/api/v1/models"`.
- `class CatalogoNoDisponible(Exception)`.
- `@dataclass(frozen=True) class ModeloOR`: `id: str`, `precio_prompt: float`, `precio_completion: float` (USD por token, `float(pricing["prompt"])` y `float(pricing["completion"])`; si falta, 0.0), `gratis: bool` (`id` termina en `":free"`, o ambos precios == 0), `intelligence_index: float | None` y `coding_agent_index: float | None` (de `benchmarks.artificial_analysis` de cada modelo; `None` si `benchmarks` o el índice faltan).
- `@dataclass class Catalogo`: `modelos: dict[str, ModeloOR]` (por id), `viejo: bool`, `descargado: str` (fecha ISO de modificación del archivo de caché).
- `cargar_catalogo(cache_dir: Path, *, max_age_h: float = 24, red: bool = True, abrir=urllib.request.urlopen) -> Catalogo`. Archivo de caché: `cache_dir / "openrouter-models.json"`. Si existe y su mtime tiene menos de `max_age_h` horas, se usa sin llamar a `abrir`. Si no, y `red` es True, `abrir(URL_MODELOS, timeout=30)`, se leen los bytes, se escribe el caché (creando `cache_dir`) y se parsea. Si `red` es False o `abrir` lanza cualquier `Exception`: se usa el caché aunque esté viejo, con `viejo=True`; si no hay caché, `CatalogoNoDisponible` con la causa en el mensaje. El JSON tiene la forma `{"data": [modelo, ...]}`.
- `listar_pi() -> str`: `subprocess.run(["pi", "--list-models"], capture_output=True, text=True, timeout=60)`; devuelve stdout. Si el binario no existe o hay timeout, lanza `CatalogoNoDisponible` con la causa.
- `inventario_pi(texto: str) -> list[tuple[str, str]]`: cada línea no vacía se separa con `str.split()` (espacios); la primera fila, cuyo primer campo es `provider`, es el encabezado y se salta; de cada fila se toman las dos primeras columnas `(provider, model)`. El formato real está en tests/fixtures/enrutado/pi-list-models.txt.
- `VENDOR = {"anthropic": "anthropic", "openai-codex": "openai", "deepseek": "deepseek", "mistral": "mistralai", "google-gemini-cli": "google", "google-antigravity": "google", "meta": "meta"}`.
- `mapear(provider: str, model: str, catalogo: Catalogo, alias: dict[str, str] | None = None) -> str | None`, en este orden: (a) si `f"{provider}/{model}"` está en `alias`, devuelve ese valor; (b) si `provider == "openrouter"`, devuelve `model` si está en el catálogo, si no None; (c) si `provider` está en VENDOR: normaliza el modelo reemplazando con `re.sub(r"(?<=\d)-(?=\d)", ".", model)` (todo guion que tenga un dígito a cada lado: `claude-opus-5-6` → `claude-opus-5.6`, `gpt-6.2-sol` queda igual) y devuelve `f"{VENDOR[provider]}/{normalizado}"` si está en el catálogo; (d) si no, None.

3) Fixtures: copiar con bytes idénticos desk/drawer/plans/enrutado-de-modelos/fixtures/openrouter-models.json y pi-list-models.txt a tests/fixtures/enrutado/.

4) tests/enrutado/test_catalogo.py (sin red; `abrir` se reemplaza por una función que devuelve un objeto con `.read()` sobre los bytes del fixture, o que lanza OSError):
- Cargar con caché vacío en tmp_path: hay tantos modelos como entradas en el fixture; `anthropic/claude-sonnet-5.6` tiene `coding_agent_index` igual al valor leído del fixture (57); todo id con `:free` sale `gratis=True`.
- Segunda carga con caché fresco no llama a `abrir`; con `red=False` y caché, `viejo=True`; sin caché y `abrir` que lanza OSError: `CatalogoNoDisponible`.
- `inventario_pi` sobre el texto del fixture: no contiene el par del encabezado, contiene `("anthropic", "claude-opus-5-6")`, y su largo es el número de filas no vacías menos una.
- `mapear("anthropic", "claude-sonnet-5-6", cat)` == "anthropic/claude-sonnet-5.6"; `mapear("deepseek", "deepseek-flash", cat)` is None; con `alias={"deepseek/deepseek-flash": "deepseek/deepseek-v4.1-flash-1214"}` devuelve ese id; `mapear("openrouter", "z-ai/glm-5.3:free", cat)` == "z-ai/glm-5.3:free".
- Los esperados salen de leer el fixture, salvo los ids citados aquí. Nada de mocks del módulo bajo prueba.

  Decisiones de borde (comunes): desk/drawer/plans/enrutado-de-modelos/ está dentro de este repo deskops (ruta relativa a su raíz). Los tests leen fixtures con `Path(__file__).parent.parent / "fixtures" / "enrutado" / <archivo>`. Las búsquedas de texto distinguen mayúsculas. Toda fecha es datetime con tz UTC e ISO 8601 completo. Los átomos citados en atoms son contexto, no imponen nada más que lo escrito aquí. El parseo de ~/.pi/agent/secrets.env (resuelto con Path.home(), así un HOME de prueba lo cambia): líneas `NOMBRE=valor` o `export NOMBRE=valor`, se ignoran líneas vacías y las que empiezan con `#`, se quitan espacios y comillas simples o dobles envolventes, gana la última ocurrencia; archivo ausente = sin key.

  Decisiones de borde (A): las claves exactas son `m["benchmarks"]["artificial_analysis"]["intelligence_index"]` y `["coding_agent_index"]`. Un `pricing` ausente o un precio no numérico da 0.0. La respuesta de red se parsea antes de escribir el caché; si no es JSON con lista `data`, se trata como fallo de red (caché viejo o CatalogoNoDisponible) y no se escribe. `descargado` = mtime del caché como ISO UTC con segundos. inventario_pi salta solo la primera fila no vacía si su primer campo es `provider`, y salta filas con menos de dos columnas.

  Decisiones finales (A): el parseo de secrets.env no aplica a esta tarea (A no usa keys). `descargado` es `str` (ISO UTC con segundos). `gratis` = id termina en `:free`, o `pricing` presente con prompt y completion numéricos e iguales a 0; un pricing ausente o no numérico da precios 0.0 pero NO hace gratis. Un caché que existe pero no es JSON válido con lista `data` se trata como ausente. La raíz del repo es el directorio que contiene pyproject.toml; pytest ya tiene `pythonpath = ["."]`, así que `import deskops.enrutado.catalogo` funciona sin conftest nuevo; tests/enrutado/ no necesita __init__.py.

## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/enrutado/test_catalogo.py
- ruff check deskops/enrutado tests/enrutado

## Done When

_Name the observable condition that makes the task complete._

Pasan todos los comandos de Validation de esta tarea.
