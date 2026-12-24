import copy
import json
import os
import socket
import threading
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from deskops.enrutado import cuota

FIXTURES = Path(__file__).parent.parent / "fixtures" / "enrutado"


def _json(nombre):
    return json.loads((FIXTURES / nombre).read_text(encoding="utf-8"))


def _fecha(texto):
    return datetime.fromisoformat(texto.replace("Z", "+00:00"))


def _linea(contiene):
    for texto in (FIXTURES / "pi-session-errors.jsonl").read_text().splitlines():
        linea = json.loads(texto)
        if contiene in linea["message"].get("errorMessage", ""):
            return linea
    raise AssertionError(contiene)


def _sesiones(tmp_path, *lineas):
    archivo = tmp_path / "sesiones" / "x" / "s.jsonl"
    archivo.parent.mkdir(parents=True, exist_ok=True)
    archivo.write_text("".join(json.dumps(x) + "\n" for x in lineas))
    return tmp_path / "sesiones"


def _bloqueos(tmp_path, linea):
    ahora = _fecha(linea["timestamp"]) + timedelta(seconds=1)
    return cuota.bloqueos_sesiones(_sesiones(tmp_path, linea), ahora)


def _correr_fixture():
    lineas = (FIXTURES / "pi-auth-check.jsonl").read_text().splitlines()
    por_provider = {json.loads(x)["provider"]: x for x in lineas}
    return lambda argv: por_provider[argv[argv.index("--provider") + 1]]


def test_auth():
    providers = [
        "anthropic",
        "openai-codex",
        "google-gemini-cli",
        "deepseek",
        "openrouter",
        "mistral",
    ]
    clases, bloqueos = cuota.auth_pi(providers, correr=_correr_fixture())
    assert [b.alcance for b in bloqueos] == ["google-gemini-cli"]
    assert clases == {
        "anthropic": "plan",
        "openai-codex": "plan",
        "deepseek": "api",
        "openrouter": "api",
        "mistral": "api",
    }


def test_auth_invalida_no_bloquea():
    avisos = []
    resultado = cuota.auth_pi(["x"], correr=lambda _: "nada", advertencias=avisos)
    assert resultado == ({}, [])
    assert avisos == ["pi-auth: desconocido (JSONDecodeError)"]


def test_deepseek():
    datos = _json("deepseek-balance.json")
    (bloqueo,) = cuota.deepseek("k", obtener=lambda url, headers: datos)
    assert (bloqueo.alcance, bloqueo.hasta) == ("deepseek", None)


def test_openrouter():
    datos = _json("openrouter-key.json")
    presupuesto = datos["data"]["effective_budget"]
    uso, bloqueos = cuota.openrouter("k", obtener=lambda url, headers: datos)
    assert uso == presupuesto["spend_usd"] / presupuesto["limit_usd"]
    assert bloqueos == []

    agotado = copy.deepcopy(datos)
    agotado["data"]["limit_remaining"] = 0
    _, (bloqueo,) = cuota.openrouter("k", obtener=lambda url, headers: agotado)
    assert bloqueo.alcance == "openrouter:pago"
    assert bloqueo.hasta == _fecha(presupuesto["resets_at"])


def test_fuentes_sin_key_o_con_error_no_bloquean():
    def falla(url, headers):
        raise OSError("sin red")

    avisos = []
    assert cuota.openrouter(None, advertencias=avisos) == (None, [])
    assert cuota.deepseek("k", obtener=falla, advertencias=avisos) == []
    assert avisos == [
        "openrouter: desconocido (sin key)",
        "deepseek: desconocido (OSError)",
    ]


def test_sesiones_saldo_insuficiente_y_exito_posterior(tmp_path):
    linea = _linea("402 Insufficient Balance")
    (bloqueo,) = _bloqueos(tmp_path, linea)
    assert (bloqueo.alcance, bloqueo.hasta) == ("deepseek", None)

    exito = copy.deepcopy(linea)
    exito["message"]["stopReason"] = "stop"
    momento = _fecha(linea["timestamp"]) + timedelta(minutes=1)
    exito["timestamp"] = momento.isoformat()
    directorio = _sesiones(tmp_path, linea, exito)
    assert cuota.bloqueos_sesiones(directorio, momento) == []


def test_sesiones_reset_after(tmp_path):
    linea = _linea("reset after")
    reset = cuota._RESET_AFTER.search(linea["message"]["errorMessage"])
    horas, minutos, segundos = (int(g or 0) for g in reset.groups())
    duracion = timedelta(hours=horas, minutes=minutos, seconds=segundos)
    assert duracion
    (bloqueo,) = _bloqueos(tmp_path, linea)
    assert bloqueo.alcance == "google-gemini-cli"
    assert bloqueo.hasta == _fecha(linea["timestamp"]) + duracion


def test_sesiones_try_again(tmp_path):
    linea = _linea("Try again in ~40 min")
    (bloqueo,) = _bloqueos(tmp_path, linea)
    assert bloqueo.alcance == "openai-codex"
    assert bloqueo.hasta == _fecha(linea["timestamp"]) + timedelta(minutes=40)


def test_sesiones_sin_capacidad_es_por_modelo(tmp_path):
    linea = _linea("No capacity available for model")
    (bloqueo,) = _bloqueos(tmp_path, linea)
    assert bloqueo.alcance == f"google-gemini-cli/{linea['message']['model']}"


def test_sesiones_timeout_no_bloquea(tmp_path):
    assert _bloqueos(tmp_path, _linea("Request timed out.")) == []


def test_codex(tmp_path):
    linea = _json("codex-rate-limits.jsonl")
    ahora = _fecha(linea["timestamp"]) + timedelta(seconds=10)
    primario = linea["payload"]["rate_limits"]["primary"]
    archivo = tmp_path / "s.jsonl"
    archivo.write_text(json.dumps(linea) + "\n")
    assert cuota.codex(tmp_path, ahora) == (primario["used_percent"] / 100, [])

    primario["used_percent"] = 100
    archivo.write_text(json.dumps(linea) + "\n")
    uso, (bloqueo,) = cuota.codex(tmp_path, ahora)
    assert uso == 1
    assert bloqueo.alcance == "openai-codex"
    assert bloqueo.hasta == datetime.fromtimestamp(primario["resets_at"], UTC)

    primario["resets_in_seconds"] = 60
    assert "resets_at" in primario
    archivo.write_text(json.dumps(linea) + "\n")
    _, (bloqueo,) = cuota.codex(tmp_path, ahora)
    assert bloqueo.hasta == _fecha(linea["timestamp"]) + timedelta(seconds=60)


def test_codex_toma_el_archivo_mas_nuevo(tmp_path):
    linea = _json("codex-rate-limits.jsonl")
    ahora = _fecha(linea["timestamp"])
    # Names sort opposite to mtime, so only mtime can pick the right one.
    for nombre, usado, mtime in (("a.jsonl", 30, 2000), ("b.jsonl", 70, 1000)):
        linea["payload"]["rate_limits"]["primary"]["used_percent"] = usado
        archivo = tmp_path / nombre
        archivo.write_text(json.dumps(linea) + "\n")
        os.utime(archivo, (mtime, mtime))
    assert cuota.codex(tmp_path, ahora) == (0.3, [])


def test_codex_sin_used_percent(tmp_path):
    linea = _json("codex-rate-limits.jsonl")
    del linea["payload"]["rate_limits"]["primary"]["used_percent"]
    (tmp_path / "s.jsonl").write_text(json.dumps(linea) + "\n")
    assert cuota.codex(tmp_path, _fecha(linea["timestamp"])) == (None, [])


def test_clase_y_bloqueado():
    pago = cuota.Bloqueo("openrouter:pago", None, "x", "openrouter")
    estado = cuota.EstadoCuentas(clases={"anthropic": "plan"}, bloqueos=[pago])
    assert cuota.clase("local", "m", estado, set()) == "gratis"
    assert cuota.clase("openrouter", "a:free", estado, set()) == "gratis"
    assert cuota.clase("openrouter", "a", estado, {"a"}) == "gratis"
    assert cuota.clase("anthropic", "m", estado, set()) == "plan"
    assert cuota.clase("openrouter", "a", estado, set()) == "api"
    assert cuota.bloqueado("openrouter", "a", "api", estado) == pago
    assert cuota.bloqueado("openrouter", "a", "gratis", estado) is None


def test_estado(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("OPENROUTER_API_KEY", "k")
    monkeypatch.setenv("DEEPSEEK_API_KEY", "k")
    respuestas = {
        "https://openrouter.ai/api/v1/key": _json("openrouter-key.json"),
        "https://api.deepseek.com/user/balance": _json("deepseek-balance.json"),
    }
    resultado = cuota.estado(
        ["anthropic"],
        correr=_correr_fixture(),
        obtener=lambda url, headers: respuestas[url],
        locales=(),
    )
    assert resultado.clases == {"anthropic": "plan"}
    assert [b.fuente for b in resultado.bloqueos] == ["deepseek"]
    assert list(resultado.uso) == ["openrouter"]
    assert resultado.advertencias == []


def test_estado_ordena_pi_auth_antes_que_pi_sesiones(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    linea = _linea("No capacity available for model")
    resultado = cuota.estado(
        ["google-gemini-cli"],
        ahora=_fecha(linea["timestamp"]) + timedelta(seconds=1),
        dir_sesiones=_sesiones(tmp_path, linea),
        correr=_correr_fixture(),
    )
    assert [b.fuente for b in resultado.bloqueos] == ["pi-auth", "pi-sesiones"]


@contextmanager
def _servidor_local(rutas):
    class Modelos(BaseHTTPRequestHandler):
        def do_GET(self):
            rutas.append(self.path)
            cuerpo = b'{"data": []}'
            self.send_response(200)
            self.send_header("Content-Length", str(len(cuerpo)))
            self.end_headers()
            self.wfile.write(cuerpo)

        def log_message(self, *args):
            pass

    servidor = HTTPServer(("127.0.0.1", 0), Modelos)
    hilo = threading.Thread(target=servidor.serve_forever)
    hilo.start()
    try:
        yield servidor.server_port
    finally:
        servidor.shutdown()
        hilo.join()
        servidor.server_close()


def _puerto_cerrado():
    with socket.socket() as libre:
        libre.bind(("127.0.0.1", 0))
        return libre.getsockname()[1]


def _modelos_json(home, puerto):
    archivo = home / ".pi" / "agent" / "models.json"
    archivo.parent.mkdir(parents=True, exist_ok=True)
    datos = {"providers": {"local": {"baseUrl": f"http://127.0.0.1:{puerto}/v1"}}}
    archivo.write_text(json.dumps(datos))
    return archivo


def test_locales_vivo(tmp_path):
    rutas, avisos = [], []
    with _servidor_local(rutas) as puerto:
        modelos = _modelos_json(tmp_path, puerto)
        assert cuota.locales(["local"], modelos, advertencias=avisos) == []
    assert rutas == ["/v1/models"]
    assert avisos == []


def test_locales_muerto(tmp_path):
    modelos = _modelos_json(tmp_path, _puerto_cerrado())
    esperado = cuota.Bloqueo("local", None, "servidor local no responde", "local")
    assert cuota.locales(["local"], modelos) == [esperado]


def test_locales_sin_base_url_advierte(tmp_path):
    modelos = tmp_path / "models.json"
    modelos.write_text('{"providers": {"local": {}}}')
    avisos = []
    assert cuota.locales(["local"], modelos, advertencias=avisos) == []
    assert avisos == ["local: desconocido (local sin baseUrl: KeyError)"]


def test_estado_pone_primero_el_servidor_local_muerto(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    _modelos_json(tmp_path, _puerto_cerrado())
    resultado = cuota.estado(["google-gemini-cli"], correr=_correr_fixture())
    assert [b.fuente for b in resultado.bloqueos] == ["local", "pi-auth"]


def test_leer_key(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    secrets = tmp_path / "secrets.env"
    secrets.write_text("export OPENROUTER_API_KEY=abc\n")
    assert cuota.leer_key("OPENROUTER_API_KEY", secrets) == "abc"
    secrets.write_text("OPENROUTER_API_KEY=\"'abc'\"\n")
    assert cuota.leer_key("OPENROUTER_API_KEY", secrets) == "'abc'"
