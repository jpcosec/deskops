"""C7: `deskops listen` corre los hooks que disparan las escrituras del store.

Especificación: la tarea C7 y la regla de JP del 16-12 (declarar un tipo declara sus hooks; el
anclaje al código detecta mutaciones). Los hooks de documento son los __hooks__ del modelo
(sldb.api.hooks_due); los de ancla, anchor_hooks en desk/config.json.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from conftest import Desk

MODEL = """
from sldb.api import StructuredNLDoc
from pydantic import Field


class HookNoteDoc(StructuredNLDoc):
    __hooks__ = [
        {"name": "al-crear", "on": ["create"], "run": "touch fired-create-{name}"},
        {"name": "al-cerrar", "on": ["update"], "when": 'status = "closed"', "run": "touch fired-closed-{name}"},
    ]
    __template__ = "---\\nstatus: \\u2e22rev\\u2022status\\u2e25\\n---\\n\\n# \\u2e22rev\\u2022title\\u2e25\\n"

    title: str = Field(description="Title.")
    status: str = Field(default="open", description="open or closed.")
"""


def _sldb(desk: Desk, *argv: str) -> None:
    store = str(desk.root / ".sldb")
    result = subprocess.run(
        ["sldb", *argv, "--store", store, "--pythonpath", str(desk.root)], cwd=desk.root, capture_output=True, text=True
    )
    assert result.returncode == 0, result.stderr or result.stdout


def _listen(desk: Desk) -> dict:
    return json.loads(desk.run("listen", "--once", "--format", "json").stdout)


def test_listen_corre_los_hooks_de_crear_y_de_un_update_que_cumple_el_when(desk: Desk) -> None:
    (desk.root / "hookmodels.py").write_text(MODEL, encoding="utf-8")
    _sldb(desk, "models", "add", "hookmodels:HookNoteDoc")
    assert _listen(desk)["started"] is True, "la primera vez arranca desde el presente"

    (desk.root / "notes").mkdir()
    _sldb(
        desk,
        "docs",
        "create",
        "--model",
        "HookNoteDoc",
        "-o",
        "notes/n1.md",
        "--name",
        "n1",
        '{"title": "Uno", "status": "open"}',
    )
    ran = _listen(desk)["ran"]
    assert [item["hook"] for item in ran] == ["al-crear"] and ran[0]["returncode"] == 0
    assert (desk.root / "fired-create-n1").is_file()

    _sldb(desk, "docs", "update", "n1", '{"title": "Uno", "status": "open"}', "--merge")
    assert _listen(desk)["ran"] == [], "un update que no cumple el when no corre nada"
    _sldb(desk, "docs", "update", "n1", '{"status": "closed"}', "--merge")
    assert [item["hook"] for item in _listen(desk)["ran"]] == ["al-cerrar"]
    assert (desk.root / "fired-closed-n1").is_file()
    assert _listen(desk)["ran"] == [], "sin escrituras nuevas no corre nada"


def test_listen_corre_el_anchor_hook_cuando_cambia_el_codigo_anclado(desk: Desk) -> None:
    code = desk.root / "m.py"
    code.write_text("def f():\n    return 1\n", encoding="utf-8")
    config = desk.root / "desk" / "config.json"
    data = json.loads(config.read_text(encoding="utf-8")) if config.is_file() else {}
    hooks = [{"name": "codigo-cambio", "states": ["changed", "lost"], "run": "touch fired-{state}"}]
    config.write_text(json.dumps({**data, "anchor_hooks": hooks}), encoding="utf-8")
    _sldb(desk, "models", "add", "sldb.models.code_anchor_doc:CodeAnchorDoc")
    _sldb(desk, "anchors", "record", "code:m.py::f", "--write", "anchors/f.md", "--claim", "f devuelve 1")
    _sldb(desk, "anchors", "check")
    _listen(desk)

    code.write_text("def f():\n    return 2\n", encoding="utf-8")
    _sldb(desk, "anchors", "check")
    ran = _listen(desk)["ran"]
    assert [item["hook"] for item in ran] == ["codigo-cambio"]
    assert Path(desk.root / "fired-changed").is_file()
