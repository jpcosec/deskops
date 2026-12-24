"""Billing class, blocks and usage per model-provider account."""

from __future__ import annotations

import json
import os
import re
import subprocess
import urllib.request
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from functools import partial
from pathlib import Path

Correr = Callable[[list[str]], str]
Obtener = Callable[[str, dict], dict]

_URL_OPENROUTER = "https://openrouter.ai/api/v1/key"
_URL_DEEPSEEK = "https://api.deepseek.com/user/balance"
_ERRORES_CUOTA = (
    "402",
    "429",
    "Key limit exceeded",
    "usage limit",
    "exhausted your capacity",
    "Individual quota reached",
    "Insufficient",
    "insufficient",
    "used up",
    "No capacity available",
    "billing_not_configured",
    "rate-limited",
    "rate limit",
)
_RESET_AFTER = re.compile(r"reset after (?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s)?")
_TRY_AGAIN = re.compile(r"Try again in ~?(\d+) ?min")


@dataclass(frozen=True)
class Bloqueo:
    alcance: str
    hasta: datetime | None
    motivo: str
    fuente: str


@dataclass
class EstadoCuentas:
    clases: dict[str, str] = field(default_factory=dict)
    bloqueos: list[Bloqueo] = field(default_factory=list)
    uso: dict[str, float] = field(default_factory=dict)
    advertencias: list[str] = field(default_factory=list)


def _advertir(advertencias: list[str] | None, fuente: str, causa: object) -> None:
    if advertencias is not None:
        advertencias.append(f"{fuente}: desconocido ({causa})")


def _fecha(texto: str) -> datetime:
    fecha = datetime.fromisoformat(texto.replace("Z", "+00:00"))
    if fecha.tzinfo is None:
        raise ValueError("fecha sin zona")
    return fecha.astimezone(UTC)


def leer_key(nombre: str, secrets: Path | None = None) -> str | None:
    if nombre in os.environ:
        return os.environ[nombre]
    secrets = secrets or Path.home() / ".pi/agent/secrets.env"
    try:
        lineas = secrets.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError):
        return None
    valor = None
    for linea in lineas:
        linea = linea.strip()
        if not linea or linea.startswith("#"):
            continue
        clave, separador, resto = linea.removeprefix("export ").partition("=")
        if separador and clave.strip() == nombre:
            valor = resto.strip()
            if len(valor) >= 2 and valor[0] == valor[-1] and valor[0] in "\"'":
                valor = valor[1:-1]
    return valor or None


def _correr(argv: list[str]) -> str:
    return subprocess.run(argv, capture_output=True, text=True, timeout=30).stdout


def auth_pi(
    providers: Iterable[str],
    correr: Correr | None = None,
    advertencias: list[str] | None = None,
) -> tuple[dict[str, str], list[Bloqueo]]:
    clases: dict[str, str] = {}
    bloqueos: list[Bloqueo] = []
    for provider in providers:
        argv = ["pi", "auth", "check", "--provider", provider, "--json", "--no-refresh"]
        try:
            datos = json.loads((correr or _correr)(argv))
            listo = datos["status"] == "ready"
            tipo = datos.get("authType")
            motivo = str(datos.get("reason") or datos["status"])[:200]
        except Exception as error:  # an unknown account never blocks
            _advertir(advertencias, "pi-auth", type(error).__name__)
            continue
        if tipo in ("oauth", "api_key"):
            clases[provider] = "plan" if tipo == "oauth" else "api"
        if not listo:
            bloqueos.append(Bloqueo(provider, None, motivo, "pi-auth"))
    return clases, bloqueos


def _lineas_json(archivo: Path, fuente: str, advertencias: list[str] | None) -> Iterator[dict]:
    try:
        with archivo.open(encoding="utf-8") as abierto:
            lineas = abierto.readlines()
    except (OSError, UnicodeError) as error:
        _advertir(advertencias, fuente, type(error).__name__)
        return
    invalidas = False
    for linea in lineas:
        if not linea.strip():
            continue
        try:
            dato = json.loads(linea)
        except ValueError:
            invalidas = True
            continue
        if isinstance(dato, dict):
            yield dato
    if invalidas:
        _advertir(advertencias, fuente, f"JSON inválido en {archivo.name}")


def _hasta(texto: str, momento: datetime, cooldown_min: float) -> datetime | None:
    reset = _RESET_AFTER.search(texto)
    if reset and any(reset.groups()):
        horas, minutos, segundos = (int(g or 0) for g in reset.groups())
        return momento + timedelta(hours=horas, minutes=minutos, seconds=segundos)
    reintento = _TRY_AGAIN.search(texto)
    if reintento:
        return momento + timedelta(minutes=int(reintento.group(1)))
    if "429" in texto:
        return momento + timedelta(minutes=cooldown_min)
    return None


def _anotar(
    linea: dict,
    ahora: datetime,
    errores: dict[str, tuple[datetime, str]],
    exitos: dict[str, datetime],
) -> None:
    """Record a session line as a quota error or as a success, per scope."""
    mensaje = linea.get("message")
    if not isinstance(mensaje, dict) or mensaje.get("role") != "assistant":
        return
    provider, model = mensaje.get("provider"), mensaje.get("model")
    try:
        momento = _fecha(linea["timestamp"])
    except (KeyError, TypeError, ValueError, AttributeError):
        return
    if not provider:
        return
    if mensaje.get("stopReason") != "error":
        if momento <= ahora:
            for alcance in (provider, f"{provider}/{model}"):
                exitos[alcance] = max(momento, exitos.get(alcance, momento))
        return
    texto = str(mensaje.get("errorMessage") or "")
    if not any(marca in texto for marca in _ERRORES_CUOTA):
        return
    por_modelo = "No capacity available for model" in texto or (
        provider == "openrouter" and str(model).endswith(":free")
    )
    alcance = f"{provider}/{model}" if por_modelo else provider
    if alcance not in errores or momento > errores[alcance][0]:
        errores[alcance] = (momento, texto)


def bloqueos_sesiones(
    dir_sesiones: Path,
    ahora: datetime,
    ventana_h: float = 24,
    cooldown_min: float = 60,
    advertencias: list[str] | None = None,
) -> list[Bloqueo]:
    desde = (ahora - timedelta(hours=ventana_h)).timestamp()
    errores: dict[str, tuple[datetime, str]] = {}
    exitos: dict[str, datetime] = {}
    for archivo in sorted(dir_sesiones.glob("*/*.jsonl")):
        try:
            if archivo.stat().st_mtime < desde:
                continue
        except OSError as error:
            _advertir(advertencias, "pi-sesiones", type(error).__name__)
            continue
        for linea in _lineas_json(archivo, "pi-sesiones", advertencias):
            _anotar(linea, ahora, errores, exitos)

    bloqueos = []
    for alcance, (momento, texto) in errores.items():
        if alcance in exitos and exitos[alcance] > momento:
            continue
        hasta = _hasta(texto, momento, cooldown_min)
        if hasta is not None and hasta <= ahora:
            continue
        bloqueos.append(Bloqueo(alcance, hasta, texto[:200], "pi-sesiones"))
    return bloqueos


def _mtime(archivo: Path) -> float:
    try:
        return archivo.stat().st_mtime
    except OSError:
        return 0.0


def codex(
    dir_codex: Path, ahora: datetime, advertencias: list[str] | None = None
) -> tuple[float | None, list[Bloqueo]]:
    for archivo in sorted(dir_codex.rglob("*.jsonl"), key=_mtime, reverse=True):
        ultima = None
        for linea in _lineas_json(archivo, "codex", advertencias):
            payload = linea.get("payload")
            limites = payload.get("rate_limits") if isinstance(payload, dict) else None
            if isinstance(limites, dict) and isinstance(limites.get("primary"), dict):
                ultima = linea
        if ultima is None:
            continue
        primario = ultima["payload"]["rate_limits"]["primary"]
        try:
            usado = primario.get("used_percent")
            if usado is None:
                return None, []
            uso = usado / 100
            if usado < 100:
                return uso, []
            # The relative offset wins; real rollouts only carry `resets_at` (epoch).
            if primario.get("resets_in_seconds") is not None:
                segundos = timedelta(seconds=primario["resets_in_seconds"])
                hasta = _fecha(ultima["timestamp"]) + segundos
            else:
                hasta = datetime.fromtimestamp(primario["resets_at"], UTC)
        except Exception as error:
            _advertir(advertencias, "codex", type(error).__name__)
            return None, []
        if hasta <= ahora:
            return uso, []
        motivo = f"used_percent {usado}"
        return uso, [Bloqueo("openai-codex", hasta, motivo, "codex")]
    return None, []


def _obtener(url: str, headers: dict, timeout: float = 20) -> dict:
    peticion = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(peticion, timeout=timeout) as respuesta:
        return json.load(respuesta)


def openrouter(
    key: str | None,
    obtener: Obtener | None = None,
    advertencias: list[str] | None = None,
) -> tuple[float | None, list[Bloqueo]]:
    if not key:
        _advertir(advertencias, "openrouter", "sin key")
        return None, []
    try:
        cabeceras = {"Authorization": f"Bearer {key}"}
        datos = (obtener or _obtener)(_URL_OPENROUTER, cabeceras)["data"]
        presupuesto = datos.get("effective_budget") or {}
        limite = presupuesto.get("limit_usd")
        uso = presupuesto["spend_usd"] / limite if limite else None
        restante = datos.get("limit_remaining")
        bloqueos = []
        if restante is not None and restante <= 0:
            reinicio = presupuesto.get("resets_at")
            hasta = _fecha(reinicio) if reinicio else None
            motivo = "límite de la key agotado"
            bloqueos.append(Bloqueo("openrouter:pago", hasta, motivo, "openrouter"))
    except Exception as error:
        # Only the type: an error message could echo the key.
        _advertir(advertencias, "openrouter", type(error).__name__)
        return None, []
    return uso, bloqueos


def deepseek(
    key: str | None,
    obtener: Obtener | None = None,
    advertencias: list[str] | None = None,
) -> list[Bloqueo]:
    if not key:
        _advertir(advertencias, "deepseek", "sin key")
        return []
    try:
        cabeceras = {"Authorization": f"Bearer {key}"}
        disponible = (obtener or _obtener)(_URL_DEEPSEEK, cabeceras)["is_available"]
    except Exception as error:
        _advertir(advertencias, "deepseek", type(error).__name__)
        return []
    if disponible is False:
        return [Bloqueo("deepseek", None, "saldo no disponible", "deepseek")]
    return []


def locales(
    providers_locales: Iterable[str],
    modelos_json: Path | None = None,
    obtener: Obtener | None = None,
    advertencias: list[str] | None = None,
) -> list[Bloqueo]:
    """Block each local provider whose server does not answer ``GET <baseUrl>/models``."""
    modelos_json = modelos_json or Path.home() / ".pi/agent/models.json"
    obtener = obtener or partial(_obtener, timeout=3)
    bloqueos = []
    for provider in providers_locales:
        try:
            datos = json.loads(modelos_json.read_text(encoding="utf-8"))
            base = datos["providers"][provider]["baseUrl"].rstrip("/")
        except Exception as error:
            _advertir(advertencias, "local", f"{provider} sin baseUrl: {type(error).__name__}")
            continue
        try:
            obtener(f"{base}/models", {})
        except Exception:
            bloqueos.append(Bloqueo(provider, None, "servidor local no responde", "local"))
    return bloqueos


# `estado` takes a parameter named `locales`, which hides the function.
_bloqueos_locales = locales


def clase(
    provider: str,
    model: str,
    estado: EstadoCuentas,
    ids_gratis: set[str],
    locales: Iterable[str] = ("local",),
) -> str:
    if provider in locales or (provider == "openrouter" and (model.endswith(":free") or model in ids_gratis)):
        return "gratis"
    return estado.clases.get(provider, "api")


def bloqueado(provider: str, model: str, clase: str, estado: EstadoCuentas) -> Bloqueo | None:
    alcances = {provider, f"{provider}/{model}"}
    if provider == "openrouter" and clase != "gratis":
        alcances.add("openrouter:pago")
    return next((b for b in estado.bloqueos if b.alcance in alcances), None)


def estado(
    providers: Iterable[str],
    *,
    ahora: datetime | None = None,
    dir_sesiones: Path | None = None,
    dir_codex: Path | None = None,
    ventana_h: float = 24,
    cooldown_min: float = 60,
    correr: Correr | None = None,
    obtener: Obtener | None = None,
    locales: Iterable[str] = ("local",),
) -> EstadoCuentas:
    ahora = ahora or datetime.now(UTC)
    dir_sesiones = dir_sesiones or Path.home() / ".pi/agent/sessions"
    dir_codex = dir_codex or Path.home() / ".codex/sessions"
    avisos: list[str] = []
    bloqueos = _bloqueos_locales(locales, obtener=obtener, advertencias=avisos)
    clases, bloqueos_auth = auth_pi(providers, correr, avisos)
    bloqueos += bloqueos_auth
    bloqueos += deepseek(leer_key("DEEPSEEK_API_KEY"), obtener, avisos)
    uso_or, bloqueos_or = openrouter(leer_key("OPENROUTER_API_KEY"), obtener, avisos)
    uso_codex, bloqueos_codex = codex(dir_codex, ahora, avisos)
    bloqueos += bloqueos_or + bloqueos_codex
    bloqueos += bloqueos_sesiones(dir_sesiones, ahora, ventana_h, cooldown_min, avisos)
    usos = {"openai-codex": uso_codex, "openrouter": uso_or}
    uso = {nombre: valor for nombre, valor in usos.items() if valor is not None}
    return EstadoCuentas(clases, bloqueos, uso, avisos)
