import io
import json
from pathlib import Path

import pytest

from deskops.enrutado import cuota
from deskops.enrutado.catalogo import cargar_catalogo, inventario_pi
from deskops.enrutado.cuota import Bloqueo, EstadoCuentas
from deskops.enrutado.decision import SinCandidatos, elegir
from deskops.enrutado.juicio import Juicio

FIXTURES = Path(__file__).parent.parent / "fixtures" / "enrutado"
INVENTARIO = inventario_pi((FIXTURES / "pi-list-models.txt").read_text())
CONFIG = {"aliases": {"deepseek/deepseek-flash": "deepseek/deepseek-v4.1-flash-1214"}}
FUERZA_ALTA = 55


@pytest.fixture
def catalogo(tmp_path):
    crudo = (FIXTURES / "openrouter-models.json").read_bytes()
    return cargar_catalogo(tmp_path, abrir=lambda url, timeout: io.BytesIO(crudo))


def _cuentas(*bloqueos, **uso):
    lineas = (FIXTURES / "pi-auth-check.jsonl").read_text().splitlines()
    por_provider = {json.loads(x)["provider"]: x for x in lineas}
    clases, auth = cuota.auth_pi(por_provider, correr=lambda argv: por_provider[argv[argv.index("--provider") + 1]])
    return EstadoCuentas(clases, [*auth, *bloqueos], {k.replace("_", "-"): v for k, v in uso.items()}, ["un aviso"])


def _juicio(dificultad):
    return Juicio(dificultad, float(dificultad), 0.9, "implementar", {}, "jev", "juicio de Jev", "jev-1")


def _elegir(rol, catalogo, cuentas=None, dificultad=None, inventario=INVENTARIO, config=None, **extra):
    return elegir(
        rol,
        inventario=inventario,
        catalogo=catalogo,
        estado=cuentas or _cuentas(),
        juicio=None if dificultad is None else _juicio(dificultad),
        config={**CONFIG, **(config or {})},
        **extra,
    )


def test_revisor_prefiere_gratis_y_sin_fuerza(catalogo):
    decision = _elegir("revisor", catalogo)
    assert (decision.clase, decision.fuerza) == ("gratis", None)
    assert decision.umbral is None and decision.juicio is None
    assert decision.motivo.startswith("revisor: el más débil disponible; gratis")
    assert decision.advertencias == ["un aviso"]
    json.dumps(decision.como_dict())


def test_revisor_sin_gratis_toma_el_plan_mas_debil(catalogo):
    pagos = [(p, m) for p, m in INVENTARIO if p in ("anthropic", "openai-codex", "deepseek")]
    assert _elegir("revisor", catalogo, inventario=pagos).model == "claude-haiku-5-5"
    config = {"revisor_excluidos": ["anthropic/claude-haiku-5-5"]}
    decision = _elegir("revisor", catalogo, inventario=pagos, config=config)
    assert decision.model == "gpt-6.2-sol"
    assert {"candidato": "anthropic/claude-haiku-5-5", "razon": "en revisor_excluidos"} in decision.descartados


def test_dificultad_3_respeta_el_umbral(catalogo):
    decision = _elegir("executor", catalogo, dificultad=3)
    assert decision.umbral == FUERZA_ALTA and decision.fuerza >= FUERZA_ALTA
    # A igual uso, el menos fuerte de los que alcanzan.
    assert (decision.provider, decision.model) == ("anthropic", "claude-sonnet-5-6")
    assert "dificultad 3" in decision.motivo and "umbral 55" in decision.motivo
    assert decision.juicio["dificultad"] == 3


@pytest.mark.parametrize(
    ("uso", "provider"),
    [
        ({"anthropic": 0.9, "openai_codex": 0.1}, "openai-codex"),
        ({"anthropic": 0.1, "openai_codex": 0.9}, "anthropic"),
        ({"openai_codex": 0.6}, "anthropic"),  # sin dato cuenta 0.5
    ],
)
def test_entre_planes_el_de_menor_uso(catalogo, uso, provider):
    planes = [(p, m) for p, m in INVENTARIO if p in ("anthropic", "openai-codex")]
    decision = _elegir("executor", catalogo, _cuentas(**uso), 1, inventario=planes)
    assert (decision.clase, decision.provider) == ("plan", provider)


def test_un_bloqueado_nunca_sale(catalogo):
    cuentas = _cuentas(Bloqueo("anthropic", None, "usage limit", "pi-sesiones"))
    for rol, dificultad in (("revisor", None), ("executor", 0), ("executor", 3), ("tester", 3)):
        decision = _elegir(rol, catalogo, cuentas, dificultad)
        assert decision.provider != "anthropic"
        assert {"candidato": "anthropic/claude-opus-5-6", "razon": "bloqueado: usage limit"} in decision.descartados


def test_tester_no_repite_vendor(catalogo):
    decision = _elegir("tester", catalogo, dificultad=2, excluir_vendor="anthropic")
    assert not decision.or_id.startswith("anthropic/")
    razones = {d["candidato"]: d["razon"] for d in decision.descartados}
    # También por OpenRouter: cuenta el vendor, no el provider.
    for nombre in ("anthropic/claude-opus-5-6", "openrouter/anthropic/claude-opus-5.6"):
        assert razones[nombre] == "mismo vendor que el executor"


def test_umbral_inalcanzable_elige_el_mas_fuerte(catalogo):
    decision = _elegir("executor", catalogo, dificultad=3, config={"umbrales": [0, 40, 49, 99]})
    assert decision.motivo.startswith("ninguno alcanza el umbral")
    assert (decision.provider, decision.model, decision.fuerza) == ("anthropic", "claude-opus-5-6", 60)


def test_gratis_sin_fuerza_solo_con_permiso(catalogo):
    inventario = [("openrouter", "google/gemma-4-31b-it:free"), ("anthropic", "claude-haiku-5-5")]
    assert _elegir("executor", catalogo, dificultad=0, inventario=inventario).provider == "anthropic"
    config = {"gratis_sin_benchmark_arriba": True}
    decision = _elegir("executor", catalogo, dificultad=0, inventario=inventario, config=config)
    assert decision.model == "google/gemma-4-31b-it:free"


def test_sin_candidatos_lleva_los_descartados(catalogo):
    cuentas = _cuentas(Bloqueo("anthropic", None, "usage limit", "pi-sesiones"))
    with pytest.raises(SinCandidatos) as error:
        _elegir("executor", catalogo, cuentas, 0, inventario=[("anthropic", "claude-opus-5-6")])
    assert error.value.descartados == [{"candidato": "anthropic/claude-opus-5-6", "razon": "bloqueado: usage limit"}]
    with pytest.raises(SinCandidatos):  # solo queda uno sin fuerza conocida
        _elegir("executor", catalogo, dificultad=0, inventario=[("openrouter", "google/gemma-4-31b-it:free")])


def test_rol_desconocido(catalogo):
    with pytest.raises(ValueError, match="rol desconocido"):
        _elegir("supervisor", catalogo, dificultad=1)
