---
sldb:
  by: agent
  at: '2026-12-24T18:26:27Z'
  authority: generated
  via: save_document_payload
id: task-enrutado-d-decision-por-rol-cli-review-y-dispatch
status: ready_for_closeout
summary: ''
tags: []
current_node: ritual-closeout
history:
- task_hands_to_testing
- task_hands_to_closeout
references:
- desk/drawer/plans/enrutado-de-modelos/README.md
- 7fecd39e7f525f900a30ec767148d26ad23e9037
depends_on:
- task-enrutado-a-catalogo-de-modelos-desde-openrouter-y-pi
- task-enrutado-b-cuota-y-bloqueos-por-cuenta
- task-enrutado-c-juicio-de-jev-sobre-la-tarea
pills: []
files:
- deskops/enrutado/decision.py
- deskops/operations/enrutado.py
- deskops/operations/interface.py
- deskops/operations/review.py
- deskops/operations/despacho.py
- desk/config.json
- desk/atoms/atom-workflow-role-model-routing.md
- tests/enrutado/test_decision.py
- tests/enrutado/test_cableado.py
pointers: []
task_type: task.code
inherits_from: []
inherit_acceptance_context: false
atoms:
- atom-workflow-role-model-routing
- atom-jev-filtra-y-propone-en-deskops-no-reemplaza-las-compuertas-ni-decide-por-jp
---

# Enrutado D: decisión de modelo por rol, comandos route y cableado en review y dispatch

## Rationale

_Explain why this task exists or the business driver behind it._

Pieza D del plan desk/drawer/plans/enrutado-de-modelos/README.md (pedido de JP 2026-12-24): junta catálogo, cuota y juicio en una decisión por rol y la usa al revisar y al despachar.

## Goal

_Describe the concrete result this task must produce._

deskops/enrutado/decision.py elige provider y modelo por rol según el contrato de Implementation Path; deskops route explain y deskops route accounts la muestran; review preflight/bundle y dispatch prepare la usan con routing.enabled; el átomo atom-workflow-role-model-routing describe la regla nueva.

## Scope

_State what is in scope and what is out of scope._

Entra: deskops/enrutado/decision.py; un módulo de operaciones deskops/operations/enrutado.py con route_explain y route_accounts (decorados con _operation, cli=("route","explain") y ("route","accounts"), solo lectura) importados en deskops/operations/interface.py como las demás familias; el cambio en deskops/operations/review.py (_write_attempt y la elección de engine) y en deskops/operations/despacho.py (dispatch_prepare); la sección routing en desk/config.json con enabled true y los valores por defecto del plan; reescribir el cuerpo y el Answer de desk/atoms/atom-workflow-role-model-routing.md con la regla nueva; tests en tests/enrutado/test_decision.py y tests/enrutado/test_cableado.py. Sale: cambiar catalogo.py, cuota.py o juicio.py más allá de lo que la decisión necesite importar.

## Implementation Path

_Outline the expected implementation route or affected surface._

Contrato completo (copiado del plan; no hace falta leer otro archivo). Rutas relativas a la raíz del repo deskops. Depende de deskops/enrutado/catalogo.py (Catalogo, ModeloOR, cargar_catalogo, listar_pi, inventario_pi, mapear, VENDOR), deskops/enrutado/cuota.py (EstadoCuentas, Bloqueo, estado, clase, bloqueado) y deskops/enrutado/juicio.py (Juicio, juzgar_tarea), ya integrados por las tareas A, B y C: leerlos antes de empezar.

1) Config: agregar a desk/config.json la sección `"routing": {"enabled": true, "cache_dir": "~/.cache/deskops/enrutado", "aliases": {"deepseek/deepseek-flash": "deepseek/deepseek-v4.1-flash-1214"}, "local_providers": ["local"], "ventana_h": 24, "cooldown_min": 60, "dificultad_por_defecto": 2, "umbrales": [0, 40, 49, 55], "gratis_sin_benchmark_arriba": false, "revisor_excluidos": [], "revisor_perfil": "runtime-pi-deepseek-flash"}`. Se lee con `_config(root)` de deskops/operations/_comun.py (mezcla config.json y config.local.json). Sin sección o con `enabled: false`, nada de lo de abajo se activa.

2) deskops/enrutado/decision.py:
- `@dataclass class Candidato`: `provider`, `model`, `or_id: str | None`, `clase` (gratis|plan|api), `fuerza: float | None` (coding_agent_index; si falta, intelligence_index; si faltan ambos, None), `precio: float` (precio_prompt + precio_completion del catálogo; 0 si no hay or_id), `uso: float | None` (estado.uso del provider), `vendor: str` (parte de or_id antes de "/"; sin or_id, VENDOR.get(provider, provider)).
- `@dataclass class Decision`: `rol`, `provider`, `model`, `or_id`, `clase`, `fuerza`, `umbral: float | None`, `juicio: dict | None` (asdict del Juicio; None para revisor), `motivo: str`, `descartados: list[dict]` (`{"candidato": "provider/model", "razon": str}`), `catalogo_viejo: bool`, `advertencias: list[str]`; método `como_dict()`.
- `elegir(rol, *, inventario, catalogo, estado, juicio=None, config: dict, excluir_vendor: str | None = None) -> Decision`. `rol` ∈ {"revisor", "executor", "tester"}; otro valor → ValueError. Pasos: (a) para cada `(provider, model)` del inventario arma un Candidato con `mapear(..., alias=config["aliases"])`, `clase(...)` con `ids_gratis` = ids del catálogo con `gratis=True` y `bloqueado(...)`; los bloqueados van a `descartados` con razón `"bloqueado: <motivo>"`. (b) Si `excluir_vendor`, se descartan los de ese vendor (razón `"mismo vendor que el executor"`).
- Revisor (busca hacia abajo; un modelo peor prueba mejor el brief): elegibles = gratis (con o sin fuerza) y plan/api con fuerza no None, menos los de `revisor_excluidos` (strings "provider/model"). Orden: gratis primero (fuerza None antes que cualquier número, después fuerza ascendente), luego plan por fuerza ascendente, luego api por precio ascendente. `umbral = None`. Motivo, por ejemplo: `"revisor: el más débil disponible; gratis"`.
- Executor y tester (buscan hacia arriba): `umbral = config["umbrales"][juicio.dificultad]` (lista indexada por dificultad 0..3). Elegibles = fuerza no None y ≥ umbral; los gratis sin fuerza solo si `gratis_sin_benchmark_arriba` es true. Orden: gratis, luego plan (menor `uso` primero; uso None cuenta 0.5; a igual uso, menor fuerza primero para no gastar la cuota de los fuertes), luego api por precio ascendente. Si ninguno alcanza el umbral: el de mayor fuerza entre los no descartados, con motivo que empieza con `"ninguno alcanza el umbral"`. Si no queda ninguno: `SinCandidatos` (excepción) con los descartados.
- El motivo nombra rol, dificultad y umbral (si aplica), clase y uso o precio del elegido.
- `decidir(root: Path, rol: str, task: dict | None, *, excluir_vendor=None) -> Decision`: arma todo desde la config: `cargar_catalogo(cache_dir)`, `inventario_pi(listar_pi())`, `estado(providers del inventario, ventana_h, cooldown_min)`, y para executor/tester `juzgar_tarea(task, cache_dir=..., dificultad_por_defecto=...)`; las advertencias de estado y `catalogo.viejo` pasan a la Decision.

3) deskops/operations/enrutado.py: `route_explain(rol: str, *, task: str = "", root: str = ".") -> dict` con `@_operation(cli=("route", "explain"))` (solo lectura): lee la tarea con `_task_row` y `read(root, address(row["model"], row["name"]))` como hace despacho.py, para tester busca el executor previo (ver 5), y devuelve `decidir(...).como_dict()`. `route_accounts(*, root: str = ".") -> dict` con `@_operation(cli=("route", "accounts"))`: estado de cuentas de los providers del inventario como dict (clases, bloqueos con hasta ISO, uso, advertencias). Importarlos en deskops/operations/interface.py junto a las otras familias (bloque de imports del final y `__all__`). El rol `revisor` acepta task vacío.

4) deskops/operations/review.py: en `_write_attempt`, cuando el `engine` recibido es el por defecto implícito (el usuario no pasó --engine; distinguirlo pasando el engine crudo desde `_review_task` / `review_preflight` / `review_bundle`) y `routing.enabled` es true: `d = decidir(root, "revisor", None)`; el argv sale de `_engine_argv(root, config["routing"]["revisor_perfil"])` con el valor que sigue a `--provider` reemplazado por `d.provider` y el que sigue a `--model` por `d.model`; en manifest.json: `profile = f"routed:{d.provider}/{d.model}"`, `model = d.model`, `selection_reason = d.motivo`; se escribe `routing.json` (la Decision como dict) en la carpeta del intento. Con --engine explícito o routing deshabilitado, el comportamiento y el manifest quedan idénticos a hoy. Si `decidir` lanza `SinCandidatos` o `CatalogoNoDisponible`, se usa el engine de hoy y `selection_reason` dice por qué no se enrutó.

5) deskops/operations/despacho.py, `dispatch_prepare`: con routing.enabled, `request["model"] = decidir(root, role_name, task_data, excluir_vendor=v).como_dict()`. Para el tester, `v` = vendor del `or_id` del `model` del request.json del run del executor de la misma tarea: `runs/subagents/run-<agente executor>/request.json` o su `-a2`, con el agente que da `_agent_name(root, task_row, "executor")`; si no existe o no tiene model, `v = None`. Si `decidir` falla, request["model"] = `{"error": "<causa>"}` y el despacho sigue.

6) desk/atoms/atom-workflow-role-model-routing.md: reemplazar el Answer (hoy dice que cada rol tiene un modelo fijo) por la regla nueva en 3–5 frases: el modelo de cada rol se decide en cada despacho con deskops/enrutado (rol, juicio de Jev sobre la tarea, precios y fuerza de OpenRouter, cuota de cada cuenta), el revisor busca hacia abajo, executor y tester hacia arriba con umbral por dificultad, el tester no repite el vendor del executor, y los gratis entran sin benchmark. Editar con `deskops edit atom atom-workflow-role-model-routing answer "<texto>"` o, si ese campo no existe, editando el archivo respetando su frontmatter.

7) Tests (sin red; catálogo, inventario y estado se arman desde tests/fixtures/enrutado/ de las tareas A y B; el juicio se construye como `Juicio(...)` con la dificultad del caso):
- tests/enrutado/test_decision.py: revisor elige un gratis antes que cualquier plan; executor con dificultad 3 no elige un candidato con fuerza < 55 si hay uno ≥ 55; executor con dificultad 1 entre dos plan elegibles prefiere el de menor uso; un provider bloqueado nunca sale elegido y aparece en descartados; tester con `excluir_vendor="anthropic"` no elige un anthropic; con umbral inalcanzable elige el más fuerte y el motivo empieza con "ninguno alcanza el umbral"; un gratis sin fuerza no se elige para executor con `gratis_sin_benchmark_arriba` false.
- tests/enrutado/test_cableado.py: con un desk de prueba (como tests/deskops/test_add_task_yaml.py: git init + init_desk en tmp_path, HOME en tmp_path) y la función que corre el revisor reemplazada para capturar el argv: con routing deshabilitado el manifest es igual al de hoy (profile = engine por defecto, selection_reason "default context reviewer"); con routing habilitado y `decidir` reemplazado para devolver una Decision fija, el argv lleva `--provider` y `--model` de la decisión y existe routing.json; `dispatch_prepare` con routing escribe request.json con `model.provider` y `model.model`. Reemplazar `decidir` en estos tests es solo para aislar el cableado; la lógica de decidir se prueba con datos reales en test_decision.py.

  Decisiones de borde (comunes): desk/drawer/plans/enrutado-de-modelos/ está dentro de este repo deskops (ruta relativa a su raíz). Los tests leen fixtures con `Path(__file__).parent.parent / "fixtures" / "enrutado" / <archivo>`. Las búsquedas de texto distinguen mayúsculas. Toda fecha es datetime con tz UTC e ISO 8601 completo. Los átomos citados en atoms son contexto, no imponen nada más que lo escrito aquí. El parseo de ~/.pi/agent/secrets.env (resuelto con Path.home(), así un HOME de prueba lo cambia): líneas `NOMBRE=valor` o `export NOMBRE=valor`, se ignoran líneas vacías y las que empiezan con `#`, se quitan espacios y comillas simples o dobles envolventes, gana la última ocurrencia; archivo ausente = sin key.

  Decisiones de borde (D): firmas de lo integrado por A, B y C (leer igual los archivos): `mapear(provider, model, catalogo, alias=None) -> str | None` y `CatalogoNoDisponible` viven en deskops/enrutado/catalogo.py; `clase(provider, model, estado, ids_gratis, locales=("local",)) -> str`, `bloqueado(provider, model, clase, estado) -> Bloqueo | None` y `estado(providers, *, ahora=None, ...)` en cuota.py; `juzgar_tarea(task, *, cache_dir, dificultad_por_defecto=2, enviar=None, key=None) -> Juicio` en juicio.py. `uso` es fracción 0–1. La fuerza mezcla índices a propósito (están en la misma escala 0–100); `Decision.fuerza` guarda el valor usado. La dificultad se acota a 0..3 antes de indexar umbrales. Si el perfil del revisor no tiene `--provider` o `--model` en el argv, se agregan al final del argv `--provider X --model Y`. "Engine por defecto implícito" = el usuario no pasó --engine (cadena vacía); si la config define `review_engine`, ese engine manda y no se enruta. `review_preflight`, `review_bundle` y `_review_task` ya reciben `engine: str = ""`; pasar ese valor crudo hasta `_write_attempt` con un parámetro nuevo `enrutar: bool` = (engine crudo vacío y sin review_engine y routing.enabled). Para el executor previo se prefiere `-a2` si existe, si no el run base. `route_explain` con rol executor o tester y task vacío devuelve OperationError "falta --task". En dispatch, `request["model"]` es información para el runtime que lanza (herdr, scion o quien sea); esta tarea no cambia harness ni runtime_profile. La validación `deskops route explain executor --task ...` no necesita un executor previo.

  Decisiones finales (D): la función que corre el revisor es `_run_pi` en deskops/operations/review.py; los tests de cableado la reemplazan con monkeypatch para capturar el argv. Entre gratis de executor/tester: mayor fuerza primero, fuerza None al final. El fallback 'ninguno alcanza el umbral' elige entre los candidatos no descartados con fuerza no None; si ninguno tiene fuerza, SinCandidatos. Un candidato plan o api sin or_id tiene fuerza None, así que solo entra si es gratis. `decidir` no recibe key: juzgar_tarea la lee sola; sin key el juicio sale sin-jev con dificultad_por_defecto. `route_explain` sin caché de catálogo descarga; si no puede, OperationError con la causa. La sección routing va solo en desk/config.json de este repo; los desks de prueba de tests/ no la tienen y su comportamiento no cambia; si algún test existente falla por este cambio, se corrige el código, no el test. Rol fuera de {revisor, executor, tester}: ValueError en elegir y OperationError en route_explain; dispatch_prepare ya solo acepta executor y tester. El átomo se edita reemplazando el texto bajo `## Answer` en el archivo, sin tocar el frontmatter.

## Validation

_List the checks required before this task can close._

- python -m pytest -q tests/enrutado
- python -m pytest -q -n 4 tests/aceptacion_impl tests/deskops
- ruff check deskops tests/enrutado
- deskops route explain executor --task task-enrutado-d-decision-por-rol-cli-review-y-dispatch
- deskops route accounts

## Done When

_Name the observable condition that makes the task complete._

Pasan todos los comandos de Validation de esta tarea.
