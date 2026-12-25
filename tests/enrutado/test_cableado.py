import json
import shutil
import subprocess
from pathlib import Path

import pytest

import deskops.operations.interface as interface  # primero: sus familias no se importan antes que ella
from deskops import create, init_desk
from deskops.enrutado.catalogo import CatalogoNoDisponible
from deskops.enrutado.decision import Decision, SinCandidatos
from deskops.operations import despacho, enrutado, review
from deskops.operations.interface import OperationError

PERFIL = "runtime-pi-deepseek-flash"
PERFILES = Path(__file__).parents[2] / "desk" / "runtimes"
TASK = {
    "id": "task-obra",
    "title": "obra",
    "goal": "g",
    "scope": "s",
    "implementation_path": "i",
    "done_when": "d",
    "task_type": "task.docs",
    "validation": ["true"],
}
DECISION = Decision(
    rol="revisor",
    provider="openrouter",
    model="z-ai/glm-5.3:free",
    or_id="z-ai/glm-5.3:free",
    clase="gratis",
    fuerza=40,
    umbral=None,
    juicio=None,
    motivo="revisor: el más débil disponible; gratis",
)


@pytest.fixture()
def desk(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    root = tmp_path / "proj"
    root.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=root, check=True, capture_output=True)
    for clave, valor in (("user.name", "t"), ("user.email", "t@example.com")):
        subprocess.run(["git", "config", clave, valor], cwd=root, check=True)
    init_desk(root)
    create(root, "TaskDocsDoc", TASK)
    return root


@pytest.fixture()
def argvs(monkeypatch):
    vistos = []

    def correr(prompt, *, cwd, argv, timeout=600):
        vistos.append(argv)
        return "REFORMULACION\nok\n", "", 0

    monkeypatch.setattr(review, "_run_pi", correr)
    return vistos


def _config(root, **claves):
    archivo = root / "desk" / "config.json"
    datos = json.loads(archivo.read_text()) if archivo.is_file() else {}
    archivo.write_text(json.dumps({**datos, **claves}))


def _enrutar(root):
    (root / "desk" / "runtimes").mkdir(exist_ok=True)
    shutil.copy(PERFILES / f"{PERFIL}.md", root / "desk" / "runtimes")
    _config(root, routing={"enabled": True})


def _decidir(monkeypatch, modulo, resultado=DECISION):
    llamadas = []

    def decidir(root, rol, task, *, excluir_vendor=None):
        llamadas.append((rol, excluir_vendor))
        if isinstance(resultado, Exception):
            raise resultado
        return resultado

    monkeypatch.setattr(modulo, "decidir", decidir)
    return llamadas


def _manifest(root, recibo):
    return json.loads((root / recibo["run_dir"] / "manifest.json").read_text())


@pytest.mark.parametrize("seccion", [None, {"enabled": False}])
def test_sin_enrutado_el_manifest_es_el_de_hoy(desk, argvs, monkeypatch, seccion):
    if seccion is not None:
        _config(desk, routing=seccion)
    llamadas = _decidir(monkeypatch, review)
    recibo = interface.review_preflight("task-obra", root=str(desk))
    manifest = _manifest(desk, recibo)
    assert manifest["profile"] == recibo["engine"] == review.DEFAULT_ENGINE
    assert manifest["selection_reason"] == "default context reviewer"
    assert manifest["model"] == "haiku"
    assert argvs == [review._engine_argv(desk, review.DEFAULT_ENGINE)[0]]
    assert not (desk / recibo["run_dir"] / "routing.json").exists()
    assert llamadas == []


@pytest.mark.parametrize("operacion", [interface.review_preflight, interface.review_bundle])
def test_el_revisor_corre_el_modelo_decidido(desk, argvs, monkeypatch, operacion):
    _enrutar(desk)
    assert _decidir(monkeypatch, review) == []
    recibo = operacion("task-obra", root=str(desk))
    argv = argvs[0]
    assert argv[0] == "pi" and argv.count("--provider") == argv.count("--model") == 1
    assert argv[argv.index("--provider") + 1] == DECISION.provider
    assert argv[argv.index("--model") + 1] == DECISION.model
    manifest = _manifest(desk, recibo)
    assert manifest["profile"] == recibo["engine"] == "routed:openrouter/z-ai/glm-5.3:free"
    assert (manifest["model"], manifest["selection_reason"]) == (DECISION.model, DECISION.motivo)
    assert json.loads((desk / recibo["run_dir"] / "routing.json").read_text()) == DECISION.como_dict()


def test_un_engine_elegido_no_se_enruta(desk, argvs, monkeypatch):
    _enrutar(desk)
    llamadas = _decidir(monkeypatch, review)
    explicito = interface.review_preflight("task-obra", engine=review.DEFAULT_ENGINE, root=str(desk))
    _config(desk, review_engine=PERFIL)
    configurado = interface.review_preflight("task-obra", root=str(desk))
    assert _manifest(desk, explicito)["profile"] == review.DEFAULT_ENGINE
    assert _manifest(desk, configurado)["profile"] == PERFIL
    assert llamadas == []


@pytest.mark.parametrize("error", [SinCandidatos("revisor", []), CatalogoNoDisponible("sin caché")])
def test_sin_decision_se_usa_el_engine_de_hoy(desk, argvs, monkeypatch, error):
    _enrutar(desk)
    _decidir(monkeypatch, review, error)
    manifest = _manifest(desk, interface.review_preflight("task-obra", root=str(desk)))
    assert manifest["profile"] == review.DEFAULT_ENGINE
    assert str(error) in manifest["selection_reason"]


def test_un_perfil_sin_flags_los_recibe_al_final():
    argv = review._with_flag(review._with_flag(["pi", "--print"], "--provider", "p"), "--model", "m")
    assert argv == ["pi", "--print", "--provider", "p", "--model", "m"]


def test_dispatch_escribe_el_modelo_y_el_tester_evita_su_vendor(desk, monkeypatch):
    _enrutar(desk)
    llamadas = _decidir(monkeypatch, despacho)
    explicadas = _decidir(monkeypatch, enrutado)
    ejecutor = interface.dispatch_prepare("executor", task="task-obra", root=str(desk))
    pedido = json.loads((desk / ejecutor["run_dir"] / "request.json").read_text())
    assert (pedido["model"]["provider"], pedido["model"]["model"]) == (DECISION.provider, DECISION.model)
    interface.route_explain("tester", task="task-obra", root=str(desk))
    interface.dispatch_prepare("tester", task="task-obra", root=str(desk))
    assert llamadas == [("executor", None), ("tester", "z-ai")]
    assert explicadas == [("tester", "z-ai")]


def test_el_segundo_intento_del_executor_manda(desk):
    row = interface._task_row(str(desk), "task-obra")
    assert despacho._executor_vendor(desk, row) is None
    base = desk / "runs" / "subagents" / f"run-{despacho._agent_name(desk, row, 'executor')}"
    for carpeta, or_id in ((base, "anthropic/a"), (base.with_name(f"{base.name}-a2"), "~openai/b")):
        carpeta.mkdir(parents=True)
        (carpeta / "request.json").write_text(json.dumps({"model": {"or_id": or_id}}))
        assert despacho._executor_vendor(desk, row) == or_id.split("/")[0].lstrip("~")


def test_dispatch_sigue_si_no_se_puede_decidir(desk, monkeypatch):
    _enrutar(desk)
    _decidir(monkeypatch, despacho, CatalogoNoDisponible("sin caché"))
    assert interface.dispatch_prepare("executor", task="task-obra", root=str(desk))["request"]["model"] == {
        "error": "sin caché"
    }


def test_dispatch_sin_enrutado_no_lleva_modelo(desk, monkeypatch):
    _decidir(monkeypatch, despacho)
    assert "model" not in interface.dispatch_prepare("executor", task="task-obra", root=str(desk))["request"]


def test_route_explain_rechaza_lo_que_no_puede_explicar(desk, monkeypatch):
    with pytest.raises(OperationError, match="falta --task"):
        interface.route_explain("executor", root=str(desk))
    with pytest.raises(OperationError, match="supervisor"):
        interface.route_explain("supervisor", root=str(desk))
    _decidir(monkeypatch, enrutado, CatalogoNoDisponible("sin caché"))
    with pytest.raises(OperationError, match="sin caché"):
        interface.route_explain("revisor", root=str(desk))
