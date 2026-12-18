"""deskops escribe y lee direcciones canónicas de sldb (AD08): st/<Modelo>/<nombre>, anclas doc:st/..."""

from __future__ import annotations

import json
import subprocess
import sys

from conftest import Desk

_READ = (
    "import json, sys\n"
    "import deskops.surfaces.cli\n"
    "from deskops import documents\n"
    "a = documents.read('.', 'st/RitualDoc/ritual-testing')\n"
    "b = documents.read('.', 'RitualDoc:ritual-testing')\n"
    "print(json.dumps({'same': a == b, 'id': a.get('id'), 'address': documents.address('RitualDoc', 'x')}))\n"
)


def test_read_acepta_la_direccion_canonica_y_la_vieja(desk: Desk) -> None:
    result = subprocess.run([sys.executable, "-c", _READ], cwd=desk.root, capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr
    out = json.loads(result.stdout.splitlines()[-1])
    assert out == {"same": True, "id": "ritual-testing", "address": "st/RitualDoc/x"}


def test_recibo_de_review_tiene_sujeto_canonico_y_la_vista_task_lo_muestra(
    desk: Desk, fake_pi_env: dict[str, str]
) -> None:
    task_id = desk.add_task("Sujeto canonico")
    desk.run("review", "preflight", task_id, env_extra=fake_pi_env)

    receipt = desk.text(f"desk/reviews/{task_id}/preflight-1.md")
    assert f"subject: doc:st/TaskExternalDoc/{task_id}@sha256:" in receipt
    assert f"doc:TaskExternalDoc:{task_id}" not in receipt

    view = json.loads(desk.run("view", "task", task_id, "--format", "json").stdout)
    receipts = [item for item in json.dumps(view).split('"id": ') if f"review-{task_id}-preflight-1" in item]
    assert receipts, "la vista task no muestra el recibo cuyo sujeto es la ancla canónica"


def test_desk_update_migra_sujetos_viejos(desk: Desk, fake_pi_env: dict[str, str]) -> None:
    """Un recibo con subject doc:<Modelo>:<nombre> se reporta y --apply lo pasa a doc:st/... (AD08)."""
    import re

    task_id = desk.add_task("Recibo viejo")
    desk.run("review", "preflight", task_id, env_extra=fake_pi_env)
    receipt = next((desk.root / "desk" / "reviews" / task_id).glob("preflight-*.md"))
    text = receipt.read_text(encoding="utf-8")
    old = re.sub(r"subject: doc:st/([A-Za-z]+)/", r"subject: doc:\1:", text)
    assert old != text
    receipt.write_text(old, encoding="utf-8")
    desk.run("doctor", "--repair")

    report = desk.run("desk", "update").stdout
    assert "old address form" in report
    desk.run("desk", "update", "--apply")
    assert "subject: doc:st/" in receipt.read_text(encoding="utf-8")
    assert "old address form" not in desk.run("desk", "update").stdout
    view = desk.run("view", "task", task_id, "--format", "json").stdout
    assert f"review-{task_id}-preflight-1" in view
