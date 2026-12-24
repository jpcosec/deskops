# Enrutado de modelos por rol: decisión informada y dinámica

Pedido de JP (2026-12-24): para los roles que deskops despacha (revisor de contexto cero, executor,
tester) la elección de modelo deja de ser fija. Se decide en cada despacho con cuatro criterios:

1. **El rol.** El revisor de contexto cero (`review preflight`, `review bundle`) busca **hacia abajo**:
   mientras peor el modelo, más exigente es la prueba del brief. Executor y tester buscan **hacia arriba**,
   según la dificultad de la tarea. El tester no puede ser del mismo proveedor de modelo (vendor) que el
   executor de la misma tarea.
2. **La tarea.** Dificultad y qué se pide. Lo juzga **Jev** (TypeSafe, modelo System One, no un LLM
   generativo): un `Score` de dificultad y un `Choice` del tipo de trabajo. El código decide con esos juicios.
3. **Precios y fuerza de OpenRouter.** `GET https://openrouter.ai/api/v1/models` (sin key) trae por modelo
   `pricing` y `benchmarks.artificial_analysis` (`intelligence_index`, `coding_agent_index`).
4. **Créditos.** Si a la cuenta le queda plan o crédito, o si el modelo es gratis.

Reglas fijadas por JP en la conversación:

- No se fija un modelo por harness: se usan todas las suscripciones según se vayan gastando.
- Los gratis entran al pool tengan o no benchmark; solo tienen que ser gratis.
- Jev es el juez de la tarea; no se usa un LLM para decidir.

## Estado de hoy (2026-12-24, medido)

- `desk/roles/*.md` y `desk/config.json` fijan modelos a mano y se contradicen; `model_alias` no lo lee
  ningún `.py`; `selection_reason` está fijo en `deskops/operations/review.py` (`"default context reviewer"`).
- El revisor por defecto es `runtime-pi-deepseek-flash`, y **DeepSeek tiene saldo negativo**
  (`/user/balance` → `is_available: false`, `fixtures/deepseek-balance.json`). El preflight hoy falla.
- `pi --list-models` lista los modelos de todos los providers autenticados en pi (anthropic, openai-codex,
  deepseek, meta, mistral, mistral-vibe, openrouter, local). `pi auth check --provider P --json --no-refresh`
  dice si cada provider está listo y su `authType` (`oauth` = plan, `api_key` = de pago).

## Diseño

Paquete nuevo `deskops/enrutado/` (no existe hoy). Un módulo por pieza; las cuatro tareas del cajón
construyen una pieza cada una. Todo en pi como harness: pi corre todos los providers del pool.

### Pieza A — catálogo (`deskops/enrutado/catalogo.py`)

- `cargar_catalogo(cache_dir: Path, *, max_age_h: float = 24, red: bool = True) -> Catalogo`.
  Baja `https://openrouter.ai/api/v1/models` con `urllib.request` (sin dependencias nuevas, sin key),
  guarda el JSON crudo en `<cache_dir>/openrouter-models.json` y lo reusa si tiene menos de `max_age_h`.
  Sin red usa el caché aunque esté viejo y marca `viejo=True`. Sin red y sin caché lanza
  `CatalogoNoDisponible`.
- Cada entrada (`ModeloOR`, dataclass): `id`, `precio_prompt` y `precio_completion` (float, USD por token,
  de `pricing.prompt` y `pricing.completion`), `gratis` (`id` termina en `:free`, o ambos precios son 0),
  `intelligence_index` y `coding_agent_index` (de `benchmarks.artificial_analysis`; `None` si falta).
- `inventario_pi(texto: str) -> list[tuple[str, str]]`: parsea la tabla de `pi --list-models`
  (columnas separadas por espacios; la primera fila es el encabezado `provider model ...` y se salta).
  `listar_pi() -> str` corre `pi --list-models` con `subprocess.run` (timeout 60 s).
- `mapear(provider: str, model: str, catalogo, alias: dict[str, str]) -> str | None`, en este orden:
  1. `alias["<provider>/<model>"]` si existe (tabla explícita de `routing.aliases` en la config).
  2. Si `provider == "openrouter"`, el `model` ya es el id de OpenRouter.
  3. Vendor por provider: `anthropic→anthropic`, `openai-codex→openai`, `deepseek→deepseek`,
     `mistral→mistralai`, `google-gemini-cli→google`, `google-antigravity→google`, `meta→meta`; y en el
     modelo, cada `-` entre dos dígitos pasa a `.` (`claude-opus-5-6` → `claude-opus-5.6`). Si
     `<vendor>/<modelo normalizado>` existe en el catálogo, ese es el id.
  4. Si no, `None` (sin benchmark conocido).
- Directorio de caché: `routing.cache_dir` de la config, por defecto `~/.cache/deskops/enrutado/`.

### Pieza B — cuota (`deskops/enrutado/cuota.py`)

Clase de cobro de un candidato `(provider, model)`:

- `gratis`: provider `openrouter` y modelo con sufijo `:free`, o precios 0 en el catálogo, o provider en
  `routing.local_providers` (por defecto `["local"]`).
- `plan`: `authType == "oauth"` en `pi auth check`.
- `api`: `authType == "api_key"`.

Bloqueos (`Bloqueo`, dataclass: `alcance` = `"<provider>"` o `"<provider>/<model>"` o `"openrouter:pago"`,
`hasta: datetime | None` (None = hasta que haya un éxito posterior), `motivo`, `fuente`). Fuentes, cada una
en su función y cada una tolerante a fallos (si falla la red o el archivo, devuelve una advertencia
`desconocido`, no un bloqueo):

1. **`pi auth check --provider P --json --no-refresh`**: `status != "ready"` → bloqueo del provider.
2. **Errores en sesiones de pi**: `~/.pi/agent/sessions/*/*.jsonl` modificados en las últimas
   `routing.ventana_h` horas (por defecto 24). Líneas con `message.role == "assistant"` y
   `message.stopReason == "error"`; el texto está en `message.errorMessage`, el momento en el `timestamp`
   ISO de la línea. Clasificación del texto:
   - Cuota o crédito (bloquea): `402`, `429`, `Key limit exceeded`, `usage limit`, `exhausted your capacity`,
     `Individual quota reached`, `Insufficient`, `insufficient`, `used up`, `No capacity available`,
     `billing_not_configured`, `rate-limited`, `rate limit`.
   - Transitorio (no bloquea): `timed out`, `503`, `504`, `overloaded`, y cualquier otro.
   - Alcance: `No capacity available for model` y los `:free` de OpenRouter `rate-limited upstream` →
     `provider/model`; el resto → `provider`.
   - Hasta: `reset after 17h14m7s` → momento + esa duración; `Try again in ~40 min` → momento + 40 min;
     si no, 429 → momento + `routing.cooldown_min` (por defecto 60); 402/403/crédito/billing → `None`.
   - Un bloqueo se levanta si hay un mensaje assistant posterior **sin** error del mismo alcance.
3. **Codex**: el `.jsonl` más nuevo bajo `~/.codex/sessions/` con un evento `rate_limits`
   (`payload.rate_limits.primary.used_percent`, `resets_in_seconds`, con el `timestamp` de la línea).
   `used_percent >= 100` y reset futuro → bloqueo de `openai-codex` hasta el reset. Su
   `used_percent / 100` es el **uso** de `openai-codex`.
4. **OpenRouter**: `GET https://openrouter.ai/api/v1/key` con `OPENROUTER_API_KEY`.
   `data.limit_remaining <= 0` → bloqueo `openrouter:pago` (solo modelos de pago de OpenRouter) hasta
   `data.effective_budget.resets_at`. Uso = `spend_usd / limit_usd` de `effective_budget`.
5. **DeepSeek**: `GET https://api.deepseek.com/user/balance` con `DEEPSEEK_API_KEY`.
   `is_available == false` → bloqueo de `deepseek` con `hasta=None`.

Las keys se leen del entorno y, si faltan, de `~/.pi/agent/secrets.env` (líneas `KEY=VALUE`, con o sin
`export`). Nunca se escriben ni se imprimen.

`estado(...) -> EstadoCuentas` junta clases, bloqueos, uso por provider y advertencias.

### Pieza C — juicio de Jev (`deskops/enrutado/juicio.py`)

- `juzgar_tarea(task: dict) -> Juicio`. `POST https://api.typesafe.ai/v1/systemone`,
  `Authorization: Bearer $TYPESAFE_API_KEY`, `model: "jev-latest"`, timeout 20 s.
- `state`: `title`, `goal`, `scope`, `implementation_path`, `files`, `done_when`, `task_type` de la tarea.
- Preguntas (una request, corren en paralelo):
  - `dificultad`, `type: score`, criterios en orden: `Trivial: un cambio mecánico en uno o dos archivos,
    sin decisiones` / `Rutinaria: cambio localizado que sigue patrones existentes del repo` /
    `Difícil: varios módulos, un contrato o comando nuevo, o decisiones de diseño` /
    `Muy difícil: modelo de datos compartido, migración, varios repos o mucha ambigüedad`.
  - `tipo`, `type: choice`, criterios: `implementar`, `corregir`, `refactorizar`, `documentar`,
    `investigar`, `configurar`, cada uno con una frase que lo defina.
- `Juicio` (dataclass): `dificultad` (int 0–3: el nivel de mayor probabilidad), `dificultad_score`
  (float), `confianza`, `tipo`, `probabilidades` (dict), `fuente` (`"jev"` o `"sin-jev"`), `motivo`,
  `modelo_jev` (el `model` de la respuesta).
- Sin key, error HTTP o timeout: `fuente="sin-jev"`, `dificultad = routing.dificultad_por_defecto`
  (por defecto 2), `motivo` con la causa. No se inventa juicio.
- Caché por SHA-256 del `state` serializado (JSON con claves ordenadas) en `<cache_dir>/jev/<sha>.json`.

Respuesta real de referencia: `fixtures/jev-response.json`.

### Pieza D — decisión y cableado (`deskops/enrutado/decision.py`, CLI, review, dispatch)

`elegir(rol, task, *, root, excluir_vendor=None) -> Decision`. `rol` ∈ `revisor`, `executor`, `tester`.

- Candidatos: `inventario_pi` × `mapear` × clase × bloqueos. Se descartan los bloqueados.
- Fuerza: `coding_agent_index`; si falta, `intelligence_index`; si faltan ambos, `None`.
- **Revisor (hacia abajo)**: elegibles = gratis (con o sin fuerza) + plan/api con fuerza. Se excluyen
  los de `routing.revisor_excluidos`. Orden: gratis primero (fuerza `None` antes que cualquier número, luego
  fuerza ascendente), después plan por fuerza ascendente, después api por precio ascendente.
- **Executor/tester (hacia arriba)**: umbral = `routing.umbrales[dificultad]`, por defecto
  `[0, 40, 49, 55]` (cuartiles del `coding_agent_index` en OpenRouter el 2026-12-24). Elegibles: fuerza
  ≥ umbral; los gratis sin fuerza solo si `routing.gratis_sin_benchmark_arriba` es `true` (por defecto
  `false`). Orden: gratis, después plan (menor uso primero; uso desconocido = 0.5; a igual uso, menor
  fuerza primero para no gastar la cuota fuerte), después api por precio ascendente. Si ninguno alcanza el
  umbral: el más fuerte disponible, con motivo `"ninguno alcanza el umbral"`.
- Tester: `excluir_vendor` = vendor del modelo del executor de la misma tarea (la parte antes de `/` de su
  id de OpenRouter); se descartan los candidatos de ese vendor.
- `Decision` (serializable a JSON): `rol`, `provider`, `model`, `or_id`, `clase`, `fuerza`, `umbral`,
  `juicio` (el `Juicio` o `None` para el revisor), `motivo` (una frase con las razones que pesaron),
  `descartados` (lista de `{candidato, razon}`), `catalogo_viejo`, `advertencias`.

Cableado:

- Config `desk/config.json`, sección `routing` con `enabled` y los parámetros de arriba. Con
  `enabled: false` o sin sección, nada cambia.
- `deskops route explain <rol> --task <id>`: solo lectura; imprime la decisión, los candidatos y los
  descartados. `deskops route accounts`: imprime el estado de cuentas (clases, bloqueos, uso, advertencias).
- `review preflight` / `review bundle` sin `--engine` y con `routing.enabled`: se usa el perfil
  `runtime-pi-deepseek-flash` pero con los valores de `--provider` y `--model` de `extra_args` reemplazados
  por los de la decisión del revisor; el manifest guarda `profile: "routed:<provider>/<model>"`,
  `model`, y `selection_reason` = `motivo`; se escribe `routing.json` (la `Decision`) en la carpeta del
  intento.
- `dispatch prepare` con `routing.enabled`: `request.json` lleva `"model": <Decision>`; para el tester se
  lee el `request.json` del run del executor de la misma tarea para `excluir_vendor`.

## Fixtures reales (capturados el 2026-12-24)

`fixtures/` tiene respuestas reales, sin recortar campos salvo ids de cuenta redactados:
`openrouter-models.json` (10 modelos reales del catálogo), `pi-list-models.txt`, `pi-auth-check.jsonl`,
`pi-session-errors.jsonl` (28 errores reales de sesiones de pi), `codex-rate-limits.jsonl`,
`openrouter-key.json`, `deepseek-balance.json`, `jev-response.json`. Las tareas los copian a
`tests/fixtures/enrutado/` y los tests parsean esos bytes reales; no se escriben respuestas a mano.
