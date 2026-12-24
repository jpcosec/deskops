"""Decisión de provider y modelo por rol: catálogo, cuota y juicio de la tarea."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from .catalogo import VENDOR, Catalogo, cargar_catalogo, inventario_pi, listar_pi, mapear
from .cuota import EstadoCuentas, bloqueado, clase, estado
from .juicio import Juicio, juzgar_tarea

ROLES = ("revisor", "executor", "tester")

POR_DEFECTO: dict[str, Any] = {
    "enabled": False,
    "cache_dir": "~/.cache/deskops/enrutado",
    "aliases": {},
    "local_providers": ["local"],
    "ventana_h": 24,
    "cooldown_min": 60,
    "dificultad_por_defecto": 2,
    "umbrales": [0, 40, 49, 55],
    "gratis_sin_benchmark_arriba": False,
    "revisor_excluidos": [],
    "revisor_perfil": "runtime-pi-deepseek-flash",
}

_ORDEN_CLASE = {"gratis": 0, "plan": 1, "api": 2}
_USO_DESCONOCIDO = 0.5


@dataclass
class Candidato:
    provider: str
    model: str
    or_id: str | None
    clase: str
    fuerza: float | None
    precio: float
    uso: float | None
    vendor: str

    @property
    def nombre(self) -> str:
        return f"{self.provider}/{self.model}"


@dataclass
class Decision:
    rol: str
    provider: str
    model: str
    or_id: str | None
    clase: str
    fuerza: float | None
    umbral: float | None
    juicio: dict | None
    motivo: str
    descartados: list[dict] = field(default_factory=list)
    catalogo_viejo: bool = False
    advertencias: list[str] = field(default_factory=list)

    def como_dict(self) -> dict[str, Any]:
        return asdict(self)


class SinCandidatos(Exception):
    """Ningún modelo del inventario sirve para el rol."""

    def __init__(self, rol: str, descartados: list[dict]) -> None:
        super().__init__(f"sin candidatos para {rol} ({len(descartados)} descartados)")
        self.descartados = descartados


def config_de(root: Path) -> dict[str, Any]:
    """La sección ``routing`` de la config del desk sobre los valores por defecto."""
    from ..operations import interface  # noqa: F401 - _comun solo se importa después de interface
    from ..operations._comun import _config

    seccion = _config(root).get("routing")
    return {**POR_DEFECTO, **(seccion if isinstance(seccion, dict) else {})}


def vendor_de(or_id: str) -> str:
    """El vendor de un id de OpenRouter; los alias ``~vendor/...-latest`` son del mismo vendor."""
    return or_id.split("/", 1)[0].removeprefix("~")


def _candidato(
    provider: str, model: str, catalogo: Catalogo, cuentas: EstadoCuentas, ids_gratis: set[str], config: dict
) -> Candidato:
    or_id = mapear(provider, model, catalogo, alias=config["aliases"])
    ficha = catalogo.modelos.get(or_id) if or_id else None
    fuerza = None
    if ficha is not None:
        fuerza = ficha.coding_agent_index if ficha.coding_agent_index is not None else ficha.intelligence_index
    return Candidato(
        provider=provider,
        model=model,
        or_id=or_id,
        clase=clase(provider, model, cuentas, ids_gratis, config["local_providers"]),
        fuerza=fuerza,
        precio=ficha.precio_prompt + ficha.precio_completion if ficha else 0.0,
        uso=cuentas.uso.get(provider),
        vendor=vendor_de(or_id) if or_id else VENDOR.get(provider, provider),
    )


def _orden_revisor(c: Candidato) -> tuple:
    fuerza = -1.0 if c.fuerza is None else c.fuerza
    return _ORDEN_CLASE[c.clase], c.precio if c.clase == "api" else fuerza


def _orden_arriba(c: Candidato) -> tuple:
    fuerza = -1.0 if c.fuerza is None else c.fuerza
    if c.clase == "gratis":
        return 0, -fuerza, 0.0
    if c.clase == "plan":
        return 1, _USO_DESCONOCIDO if c.uso is None else c.uso, fuerza
    return 2, c.precio, 0.0


def _detalle(c: Candidato) -> str:
    if c.clase == "gratis":
        costo = "gratis"
    elif c.clase == "plan":
        costo = "plan, uso desconocido" if c.uso is None else f"plan, uso {c.uso:.0%}"
    else:
        costo = f"api, {c.precio * 1e6:.2f} USD por millón de tokens (prompt + completion)"
    return f"{costo}; fuerza {'desconocida' if c.fuerza is None else format(c.fuerza, 'g')}"


def _elegir_revisor(candidatos: list[Candidato]) -> tuple[Candidato, str] | None:
    elegibles = [c for c in candidatos if c.clase == "gratis" or c.fuerza is not None]
    if not elegibles:
        return None
    elegido = min(elegibles, key=_orden_revisor)
    return elegido, f"revisor: el más débil disponible; {_detalle(elegido)}"


def _elegir_arriba(
    rol: str, candidatos: list[Candidato], umbral: float, dificultad: int, fuente: str, gratis_sin_fuerza: bool
) -> tuple[Candidato, str] | None:
    pedido = f"{rol}: dificultad {dificultad} ({fuente}), umbral {umbral:g}"
    elegibles = [
        c
        for c in candidatos
        if (c.fuerza >= umbral if c.fuerza is not None else gratis_sin_fuerza and c.clase == "gratis")
    ]
    if elegibles:
        elegido = min(elegibles, key=_orden_arriba)
        return elegido, f"{pedido}; {_detalle(elegido)}"
    con_fuerza = [c for c in candidatos if c.fuerza is not None]
    if not con_fuerza:
        return None
    elegido = min(con_fuerza, key=lambda c: (-c.fuerza, _orden_arriba(c)))
    return elegido, f"ninguno alcanza el umbral; {pedido}; el más fuerte disponible: {_detalle(elegido)}"


def elegir(
    rol: str,
    *,
    inventario: Iterable[tuple[str, str]],
    catalogo: Catalogo,
    estado: EstadoCuentas,
    juicio: Juicio | None = None,
    config: dict,
    excluir_vendor: str | None = None,
) -> Decision:
    if rol not in ROLES:
        raise ValueError(f"rol desconocido {rol!r}: se espera {', '.join(ROLES)}")
    if rol != "revisor" and juicio is None:
        raise ValueError(f"el rol {rol} necesita el juicio de la tarea")
    config = {**POR_DEFECTO, **config}
    ids_gratis = {m.id for m in catalogo.modelos.values() if m.gratis}
    excluidos = config["revisor_excluidos"] if rol == "revisor" else []

    candidatos: list[Candidato] = []
    descartados: list[dict] = []
    for provider, model in inventario:
        candidato = _candidato(provider, model, catalogo, estado, ids_gratis, config)
        bloqueo = bloqueado(provider, model, candidato.clase, estado)
        if bloqueo is not None:
            razon = f"bloqueado: {bloqueo.motivo}"
        elif excluir_vendor and candidato.vendor == excluir_vendor:
            razon = "mismo vendor que el executor"
        elif candidato.nombre in excluidos:
            razon = "en revisor_excluidos"
        else:
            candidatos.append(candidato)
            continue
        descartados.append({"candidato": candidato.nombre, "razon": razon})

    umbral = None
    if rol == "revisor":
        juicio = None
        resultado = _elegir_revisor(candidatos)
    else:
        dificultad = min(max(juicio.dificultad, 0), 3)
        umbral = config["umbrales"][dificultad]
        resultado = _elegir_arriba(
            rol, candidatos, umbral, dificultad, juicio.fuente, config["gratis_sin_benchmark_arriba"]
        )
    if resultado is None:
        raise SinCandidatos(rol, descartados)
    elegido, motivo = resultado
    return Decision(
        rol=rol,
        provider=elegido.provider,
        model=elegido.model,
        or_id=elegido.or_id,
        clase=elegido.clase,
        fuerza=elegido.fuerza,
        umbral=umbral,
        juicio=asdict(juicio) if juicio else None,
        motivo=motivo,
        descartados=descartados,
        catalogo_viejo=catalogo.viejo,
        advertencias=list(estado.advertencias),
    )


def cuentas_de(inventario: list[tuple[str, str]], config: dict) -> EstadoCuentas:
    """El estado de las cuentas de los providers del inventario."""
    providers = list(dict.fromkeys(provider for provider, _model in inventario))
    return estado(
        providers,
        ventana_h=config["ventana_h"],
        cooldown_min=config["cooldown_min"],
        locales=config["local_providers"],
    )


def decidir(root: Path, rol: str, task: dict | None, *, excluir_vendor: str | None = None) -> Decision:
    """La decisión para ``rol`` con el catálogo, las cuentas y el juicio de este momento."""
    config = config_de(root)
    cache_dir = Path(config["cache_dir"]).expanduser()
    catalogo = cargar_catalogo(cache_dir)
    inventario = inventario_pi(listar_pi())
    juicio = None
    if rol != "revisor":
        juicio = juzgar_tarea(
            task or {}, cache_dir=cache_dir, dificultad_por_defecto=config["dificultad_por_defecto"]
        )
    return elegir(
        rol,
        inventario=inventario,
        catalogo=catalogo,
        estado=cuentas_de(inventario, config),
        juicio=juicio,
        config=config,
        excluir_vendor=excluir_vendor,
    )
