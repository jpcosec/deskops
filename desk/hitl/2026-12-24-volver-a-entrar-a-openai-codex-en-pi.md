# Volver a entrar a openai-codex en pi

**Qué hacer:** `pi auth login openai-codex`

**Por qué:** el 2026-12-24, al cerrar las tareas de enrutado de modelos, se lanzaron 3 testers en paralelo con `openai-codex`. Refrescaron el token a la vez y OpenAI lo invalidó (`refresh_token_reused`). Hoy `pi auth check --provider openai-codex --json` responde `invalid` (`invalid_state`).

**Ojo:** `deskops route accounts` todavía lo muestra disponible, porque usa `--no-refresh` y así pi responde `ready`. El hueco está en el cajón: `task-enrutado-detecta-un-oauth-de-pi-invalido-aunque-auth-check-no-refresh-diga-ready`.

**Verificar después:** `pi auth check --provider openai-codex --json` responde `"status":"ready"`.
