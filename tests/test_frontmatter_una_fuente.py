"""El frontmatter se lee solo por sldb y cada helper común existe una sola vez.

def task-el-frontmatter-se-lee-solo-por-sldb-y-se-eliminan-los-helpers-duplicados:
ningún módulo de deskops parte el documento con ``split("---")`` y las
definiciones de ``_git``/``_yaml_scalar``/``_coerce_list``/``_now``/``_under``
viven en un solo sitio (``runtime/git.py`` y ``core/util.py``).
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

from deskops.core.util import frontmatter, markdown_body
from deskops.runtime.git import git_text

ROOT = Path(__file__).resolve().parents[1]
PAQUETE = ROOT / "deskops"

HELPER_UNICO = {
    "_git": "deskops/runtime/git.py",
    "_yaml_scalar": "deskops/core/util.py",
    "_coerce_list": "deskops/core/util.py",
    "_now": "deskops/core/util.py",
    "_under": "deskops/core/util.py",
}


def _modulos() -> list[Path]:
    return sorted(p for p in PAQUETE.rglob("*.py") if "__pycache__" not in p.parts)


def test_ningun_parseo_de_frontmatter_con_split() -> None:
    ofensores = [
        f"{ruta.relative_to(ROOT)}:{numero}"
        for ruta in _modulos()
        for numero, linea in enumerate(ruta.read_text(encoding="utf-8").splitlines(), 1)
        if re.search(r"""split\(['"]---""", linea)
    ]
    assert not ofensores, ofensores


def test_cada_helper_comun_tiene_una_sola_definicion() -> None:
    donde: dict[str, list[str]] = {nombre: [] for nombre in HELPER_UNICO}
    for ruta in _modulos():
        arbol = ast.parse(ruta.read_text(encoding="utf-8"))
        for nodo in ast.walk(arbol):
            if isinstance(nodo, (ast.FunctionDef, ast.AsyncFunctionDef)) and nodo.name in donde:
                donde[nodo.name].append(ruta.relative_to(ROOT).as_posix())
    for nombre, esperado in HELPER_UNICO.items():
        assert donde[nombre] == [esperado], f"{nombre}: {donde[nombre]}"


def test_el_frontmatter_lo_lee_sldb_y_devuelve_copia() -> None:
    texto = "---\nid: task-x\nstatus: open\n---\n\n# Título\n"
    assert frontmatter(texto) == {"id": "task-x", "status": "open"}
    copia = frontmatter(texto)
    copia["status"] = "closed"
    assert frontmatter(texto)["status"] == "open"  # el mapping cacheado de sldb no se muta


def test_el_frontmatter_ausente_o_invalido_es_vacio() -> None:
    assert frontmatter("# Sin frontmatter\n") == {}
    assert frontmatter("---\n: [\n---\n# Roto\n") == {}
    assert frontmatter("---\n- solo\n- lista\n---\n# No mapping\n") == {}


def test_el_body_sale_del_strip_de_sldb() -> None:
    assert markdown_body("---\nid: x\n---\n\n# Título\n") == "# Título\n"
    assert markdown_body("# Sin frontmatter\n") == "# Sin frontmatter\n"


def test_git_text_es_el_corredor_unico(tmp_path: Path) -> None:
    assert git_text(tmp_path, "--version").startswith("git version")
    try:
        git_text(tmp_path, "subcomando-inexistente")
    except RuntimeError as exc:
        assert "subcomando-inexistente" in str(exc)
    else:  # pragma: no cover
        raise AssertionError("git_text debió fallar ante un subcomando inexistente")
