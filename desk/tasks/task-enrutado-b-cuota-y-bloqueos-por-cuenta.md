---
sldb:
  by: agent
  at: '2026-12-24T17:45:21Z'
  authority: generated
  via: save_document_payload
id: task-enrutado-b-cuota-y-bloqueos-por-cuenta
status: ready_for_closeout
summary: ''
tags: []
current_node: ritual-closeout
history:
- task_hands_to_testing
- task_hands_to_closeout
references:
- desk/drawer/plans/enrutado-de-modelos/README.md
- d089cf403715e3567f9abebaba1b7d9d7d8394d6
depends_on: []
pills: []
files:
- deskops/enrutado/__init__.py
- deskops/enrutado/cuota.py
- tests/enrutado/test_cuota.py
- tests/fixtures/enrutado/pi-auth-check.jsonl
- tests/fixtures/enrutado/pi-session-errors.jsonl
- tests/fixtures/enrutado/codex-rate-limits.jsonl
- tests/fixtures/enrutado/openrouter-key.json
- tests/fixtures/enrutado/deepseek-balance.json
pointers: []
task_type: task.code
inherits_from: []
inherit_acceptance_context: false
atoms:
- atom-workflow-role-model-routing
---

# Enrutado B: clase de cobro, bloqueos y uso por cuenta

## Rationale

_Explain why this task exists or the business driver behind it._

Pieza B del plan desk/drawer/plans/enrutado-de-modelos/README.md (pedido de JP 2026-12-24): las suscripciones se usan según se vayan gastando, así que hay que saber qué cuenta tiene cuota y cuál no.

## Goal

_Describe the concrete result this task must produce._

Existe deskops/enrutado/cuota.py con Bloqueo, leer_key, las cinco fuentes, EstadoCuentas, clase, bloqueado y estado según el contrato de Implementation Path, probado con fixtures reales.

## Scope

_State what is in scope and what is out of scope._

Entra: deskops/enrutado/cuota.py (crear deskops/enrutado/__init__.py vacío si no existe), la copia de los fixtures pi-auth-check.jsonl, pi-session-errors.jsonl, codex-rate-limits.jsonl, openrouter-key.json y deepseek-balance.json desde desk/drawer/plans/enrutado-de-modelos/fixtures/ a tests/fixtures/enrutado/ (bytes idénticos), y tests/enrutado/test_cuota.py. Sale: catálogo, Jev, decisión, CLI, review, dispatch. No importa catalogo.py (lo hace otra tarea en paralelo): la clase gratis por precio 0 la recibe estado() como un conjunto de ids gratis ya calculado por quien llama. Sin dependencias nuevas.

## Implementation Path

_Outline the expected implementation route or affected surface._

Contrato completo (copiado del plan; no hace falta leer otro archivo). Rutas relativas a la raíz del repo deskops. Todas las fechas son `datetime` con zona UTC.

1) deskops/enrutado/__init__.py: vacío; crearlo solo si no existe. No importar deskops/enrutado/catalogo.py (lo escribe otra tarea en paralelo).

2) deskops/enrutado/cuota.py:
- `@dataclass(frozen=True) class Bloqueo`: `alcance: str` (`"<provider>"`, `"<provider>/<model>"` o `"openrouter:pago"`), `hasta: datetime | None` (None = indefinido: dura hasta que aparezca un éxito posterior del mismo alcance en las sesiones), `motivo: str` (el texto del error recortado a 200 caracteres o la razón), `fuente: str` (`"pi-auth"`, `"pi-sesiones"`, `"codex"`, `"openrouter"`, `"deepseek"`).
- `leer_key(nombre: str, secrets: Path = Path.home()/".pi/agent/secrets.env") -> str | None`: primero `os.environ[nombre]`; si no, busca en `secrets` una línea `NOMBRE=valor` o `export NOMBRE=valor` (valor sin comillas envolventes). Nunca loguea ni imprime el valor. Los nombres usados: `OPENROUTER_API_KEY` y `DEEPSEEK_API_KEY`.
- Fuente 1, `auth_pi(providers, correr=None) -> tuple[dict[str, str], list[Bloqueo]]`: por cada provider corre `pi auth check --provider P --json --no-refresh` (con `correr`, inyectable, que recibe el argv y devuelve stdout; por defecto subprocess.run con timeout 30). Parsea el JSON: `authType` `oauth` → clase `"plan"`, `api_key` → `"api"`; `status != "ready"` → `Bloqueo(alcance=P, hasta=None, motivo=reason, fuente="pi-auth")`. Formato real: tests/fixtures/enrutado/pi-auth-check.jsonl (una línea JSON por provider).
- Fuente 2, `bloqueos_sesiones(dir_sesiones: Path, ahora: datetime, ventana_h: float = 24, cooldown_min: float = 60) -> list[Bloqueo]`: lee `dir_sesiones/*/*.jsonl` cuya mtime esté dentro de `ventana_h` horas antes de `ahora`; cada línea es JSON; interesan las de `message.role == "assistant"`. El momento de cada línea es su `timestamp` ISO de nivel superior. Una línea con `message.stopReason == "error"` y `message.errorMessage` que contiene alguno de: `402`, `429`, `Key limit exceeded`, `usage limit`, `exhausted your capacity`, `Individual quota reached`, `Insufficient`, `insufficient`, `used up`, `No capacity available`, `billing_not_configured`, `rate-limited`, `rate limit` es un error de cuota; cualquier otro error (`timed out`, `503`, `504`, `overloaded`, etc.) se ignora. Alcance: si el texto contiene `No capacity available for model` o (`provider == "openrouter"` y el modelo termina en `:free`) → `"<provider>/<model>"`; si no → `"<provider>"` (provider y model salen de `message.provider` y `message.model`). Hasta: si el texto tiene `reset after <h>h<m>m<s>s` (regex `reset after (?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s)?`) → momento + esa duración; si tiene `Try again in ~<n> min` (regex `Try again in ~?(\d+) ?min`) → momento + n minutos; si no y contiene `429` → momento + `cooldown_min`; si no → None. Levantamiento: un error de cuota no produce bloqueo si hay una línea assistant posterior (momento mayor) del mismo alcance cuyo `stopReason` no es `"error"` (para alcance provider cuenta cualquier modelo de ese provider). Tampoco produce bloqueo si `hasta` ya pasó respecto de `ahora`. Si hay varios errores del mismo alcance, se queda el más reciente. Formato real: tests/fixtures/enrutado/pi-session-errors.jsonl.
- Fuente 3, `codex(dir_codex: Path, ahora: datetime) -> tuple[float | None, list[Bloqueo]]`: busca el `.jsonl` más nuevo (por mtime) bajo `dir_codex` (recursivo) que tenga alguna línea con `payload.rate_limits.primary`; toma la última de esas líneas del archivo. uso = `used_percent / 100`. Si `used_percent >= 100` y `timestamp + resets_in_seconds > ahora` → `Bloqueo("openai-codex", hasta=timestamp + resets_in_seconds, fuente="codex")`. Sin archivos o sin esa línea: `(None, [])`. Formato real: tests/fixtures/enrutado/codex-rate-limits.jsonl.
- Fuente 4, `openrouter(key: str | None, obtener=None) -> tuple[float | None, list[Bloqueo]]`: `GET https://openrouter.ai/api/v1/key` con `Authorization: Bearer <key>` (`obtener(url, headers) -> dict`, inyectable; por defecto urllib con timeout 20). uso = `effective_budget.spend_usd / effective_budget.limit_usd` (None si no hay límite). `data.limit_remaining` no nulo y `<= 0` → `Bloqueo("openrouter:pago", hasta=effective_budget.resets_at, fuente="openrouter")`. Formato real: tests/fixtures/enrutado/openrouter-key.json.
- Fuente 5, `deepseek(key: str | None, obtener=None) -> list[Bloqueo]`: `GET https://api.deepseek.com/user/balance` con Bearer. `is_available == false` → `Bloqueo("deepseek", hasta=None, motivo="saldo no disponible", fuente="deepseek")`. Formato real: tests/fixtures/enrutado/deepseek-balance.json.
- Toda fuente sin key, sin red, con error HTTP o JSON inválido no bloquea: agrega una advertencia `"<fuente>: desconocido (<causa>)"`.
- `@dataclass class EstadoCuentas`: `clases: dict[str, str]` (provider → plan|api), `bloqueos: list[Bloqueo]`, `uso: dict[str, float]` (provider → 0..1), `advertencias: list[str]`.
- `clase(provider, model, estado, ids_gratis: set[str], locales=("local",)) -> str`: `"gratis"` si provider en `locales`, o si `provider == "openrouter"` y (model termina en `:free` o model en `ids_gratis`); si no, `estado.clases.get(provider, "api")`. `ids_gratis` lo calcula quien llama (ids de OpenRouter con precio 0).
- `bloqueado(provider, model, clase, estado) -> Bloqueo | None`: el primer bloqueo cuyo alcance es el provider, o `provider/model`, o (`"openrouter:pago"` si provider es openrouter y la clase no es gratis).
- `estado(providers, *, ahora=None, dir_sesiones=~/.pi/agent/sessions, dir_codex=~/.codex/sessions, ventana_h=24, cooldown_min=60, correr=None, obtener=None) -> EstadoCuentas` junta las cinco fuentes; `uso["openai-codex"]` sale de codex y `uso["openrouter"]` de openrouter.

3) Fixtures: copiar con bytes idénticos desde desk/drawer/plans/enrutado-de-modelos/fixtures/ a tests/fixtures/enrutado/: pi-auth-check.jsonl, pi-session-errors.jsonl, codex-rate-limits.jsonl, openrouter-key.json, deepseek-balance.json.

4) tests/enrutado/test_cuota.py (sin red ni HOME real; las sesiones se copian a tmp_path/sesiones/x/s.jsonl y su mtime se deja actual; `ahora` se fija por test):
- auth: con `correr` que devuelve la línea del fixture para cada provider: google-gemini-cli bloqueado; anthropic y openai-codex clase plan; deepseek, openrouter y mistral clase api.
- deepseek: `obtener` devuelve el JSON del fixture → bloqueo deepseek con hasta None.
- openrouter: con el fixture, ningún bloqueo y uso == spend_usd/limit_usd leídos del fixture. Con una copia del dict donde `data.limit_remaining` vale 0 → bloqueo `openrouter:pago`.
- sesiones: para cada caso se toma del fixture la línea real cuyo errorMessage contiene el texto citado, y `ahora` = su timestamp + 1 segundo: "402 Insufficient Balance" (deepseek) → bloqueo deepseek, hasta None; "reset after" (google-gemini-cli) → hasta = momento + la duración que dice el texto; "Try again in ~40 min" (openai-codex) → hasta = momento + 40 min; "No capacity available for model" → alcance "google-gemini-cli/<model de esa línea>"; "Request timed out." → ningún bloqueo de ese provider por esa línea. Éxito posterior: copiar la línea del 402 de deepseek, poner `stopReason: "stop"` y timestamp +1 minuto, agregarla al archivo → deepseek ya no queda bloqueado.
- codex: con el fixture, uso de openai-codex == used_percent/100 de la línea; con una copia de la línea con used_percent 100 y `ahora` = timestamp + 10 s → bloqueo openai-codex.
- `leer_key` desde un secrets.env escrito en tmp_path con `export OPENROUTER_API_KEY=abc` y el entorno sin la variable (monkeypatch.delenv).

  Decisiones de borde (comunes): desk/drawer/plans/enrutado-de-modelos/ está dentro de este repo deskops (ruta relativa a su raíz). Los tests leen fixtures con `Path(__file__).parent.parent / "fixtures" / "enrutado" / <archivo>`. Las búsquedas de texto distinguen mayúsculas. Toda fecha es datetime con tz UTC e ISO 8601 completo. Los átomos citados en atoms son contexto, no imponen nada más que lo escrito aquí. El parseo de ~/.pi/agent/secrets.env (resuelto con Path.home(), así un HOME de prueba lo cambia): líneas `NOMBRE=valor` o `export NOMBRE=valor`, se ignoran líneas vacías y las que empiezan con `#`, se quitan espacios y comillas simples o dobles envolventes, gana la última ocurrencia; archivo ausente = sin key.

  Decisiones de borde (B): codex toma la última línea por posición en el archivo. La ventana de sesiones es mtime >= ahora - ventana_h (sin cota superior: un mtime posterior a `ahora` entra). Los éxitos que levantan un bloqueo se buscan en los mismos archivos de la ventana y solo cuentan si su momento es <= ahora. El levantamiento por éxito aplica solo a bloqueos de la fuente pi-sesiones. `estado()` llama `leer_key("OPENROUTER_API_KEY")` y `leer_key("DEEPSEEK_API_KEY")` y pasa a `openrouter` y `deepseek` el mismo `obtener(url, headers) -> dict`; cada fuente sabe su URL. El orden de `estado.bloqueos` es pi-auth, deepseek, openrouter, codex, pi-sesiones; `bloqueado` devuelve el primero que aplique en ese orden.

  Decisiones finales (B): si `pi` no existe, excede el timeout o su salida no es JSON, auth_pi no bloquea y agrega la advertencia `pi-auth: desconocido (<causa>)`. El `timestamp` de codex y de las sesiones es ISO 8601 (con `Z`). Si `used_percent` falta, uso None. Un bloqueo con `hasta=None` nunca expira por tiempo. En `estado.uso` se omite la clave cuando el uso es None. `bloqueado` usa la `clase` que recibe como argumento.

## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/enrutado/test_cuota.py
- ruff check deskops/enrutado tests/enrutado

## Done When

_Name the observable condition that makes the task complete._

Pasan todos los comandos de Validation de esta tarea.
