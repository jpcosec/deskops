"""Guardas de arquitectura sobre el AST del paquete (una regla por test).

Reglas:

1. Nada de parsear frontmatter fuera de sldb: en ``deskops/`` no puede aparecer
   un literal ``---`` suelto (el separador que cortan ``split``/``startswith``/
   comparaciones) ni una regex de frontmatter (``\\A---``). Es la aproximación
   AST a «alguien está partiendo el documento a mano en vez de leerlo con sldb».
2. Nada de subprocess a sldb: ningún argv con ``sldb`` como ejecutable ni
   ``-m sldb`` dentro de ``deskops/``; sldb se usa como biblioteca.
3. Nada de ``include_linked=False``: la lectura por defecto de sldb incluye los
   documentos enlazados; apagarlo obliga a copiar semillas a cada desk.
4. Ningún test importa una función privada de deskops (``from deskops... import
   _algo``): lo privado se prueba a través de la superficie pública.
5. Ningún módulo público de deskops sin docstring de módulo.

Las guardas corren en el CI: el paso «Run tests» ejecuta ``pytest tests`` (este
directorio incluido) y hay un paso explícito previo, «Architecture guards».

Excepciones (ratchet): ``EXCEPCIONES`` lista, con fecha 2026-12-12 (``origin/main``
``b3520e9c4``), las violaciones que ya existían al nacer la guarda; la premisa de
la tarea («arrancan sin excepciones») no se cumplía en ese commit salvo para la
regla 2. Cada test compara el contador actual contra la lista exacta: una
violación nueva no listada hace fallar, y una excepción que quedó vieja (la
violación se arregló y no se borró su entrada) también. La lista solo puede
achicarse, y achicarla es el arreglo: borrar la violación y su entrada.
"""

from __future__ import annotations

import ast
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PAQUETE = ROOT / "deskops"
TESTS = ROOT / "tests"

# Fecha de la foto inicial de excepciones: 2026-12-12.
EXCEPCIONES: dict[str, list[str]] = {
    "frontmatter_fuera_de_sldb": [
        "deskops/absolute_paths.py:scan_document",
        "deskops/absolute_paths.py:scan_document",
        "deskops/cli/commands/message.py:_parse_note",
        "deskops/cli/commands/message.py:_parse_note",
        "deskops/cli/commands/message.py:_parse_note",
        "deskops/cli/commands/promote.py:_strip_markdown_frontmatter",
        "deskops/cli/commands/promote.py:_strip_markdown_frontmatter",
        "deskops/cli/commands/promote.py:_strip_markdown_frontmatter",
        "deskops/dispatch.py:_role_body",
        "deskops/dispatch.py:_role_body",
        "deskops/doc_access.py:_task_route_summary",
        "deskops/doc_access.py:_task_route_summary",
        "deskops/doc_access.py:atom_subtype_model",
        "deskops/doc_access.py:atom_subtype_model",
        "deskops/doctor_findings.py:_body",
        "deskops/doctor_findings.py:_body",
        "deskops/doctor_findings.py:_frontmatter",
        "deskops/doctor_findings.py:_frontmatter",
        "deskops/graph/checks.py:_frontmatter_mapping",
        "deskops/graph/checks.py:_frontmatter_mapping",
        "deskops/graph/checks.py:_frontmatter_mapping",
        "deskops/integrate.py:_split_frontmatter",
        "deskops/lifecycle.py:_frontmatter_of",
        "deskops/lifecycle.py:_frontmatter_of",
        "deskops/lifecycle.py:with_hooks",
        "deskops/lifecycle.py:with_hooks",
        "deskops/lifecycle.py:with_hooks",
        "deskops/materializers/roles.py:render_pi_agent_markdown",
        "deskops/materializers/roles.py:render_pi_agent_markdown",
        "deskops/models/task_lifecycle.py:_frontmatter",
        "deskops/models/task_lifecycle.py:_frontmatter",
        "deskops/services/closure.py:_declares_materialization_sources",
        "deskops/services/closure.py:_declares_materialization_sources",
        "deskops/services/closure.py:_declares_materialization_sources",
        "deskops/services/closure.py:_without_depends_on",
        "deskops/services/closure.py:_without_depends_on",
        "deskops/services/drawer.py:_read_markdown",
        "deskops/services/drawer.py:_read_markdown",
        "deskops/services/drawer.py:_read_markdown",
        "deskops/services/issues.py:<module>",
        "deskops/services/retire.py:_frontmatter_record",
        "deskops/services/retire.py:_frontmatter_record",
        "deskops/services/targeted_tests.py:_resolve_task",
        "deskops/services/targeted_tests.py:_resolve_task",
        "deskops/tag_migration.py:<module>",
        "deskops/task_migrations.py:<module>",
        "deskops/task_migrations.py:migrate_legacy_frontmatter_keys",
        "deskops/task_migrations.py:migrate_legacy_frontmatter_keys",
        "deskops/task_migrations.py:rewrite_task_fields",
        "deskops/task_migrations.py:rewrite_task_fields",
        "deskops/task_policy.py:_body_after_frontmatter",
        "deskops/task_policy.py:_body_after_frontmatter",
    ],
    "subprocess_a_sldb": [],
    "include_linked_false": [
        "deskops/cli/commands/view.py:_receipts",
        "deskops/lifecycle.py:transitions_blocked",
        "deskops/lifecycle.py:transitions_from",
        "deskops/lifecycle.py:transitions_from",
        "deskops/lifecycle.py:transitions_holding",
        "deskops/services/adr.py:_record_relation",
        "deskops/services/atoms.py:_write_citations",
    ],
    "tests_importan_privadas": [
        "tests/test_ascii_ids.py:deskops.integrate._receipt_commit",
        "tests/test_ascii_ids.py:deskops.specs.compiler._slugify",
        "tests/test_config.py:deskops.dispatch._dispatch_config",
        "tests/test_dispatch.py:deskops.dispatch._limits_reason_from_log",
        "tests/test_dispatch.py:deskops.dispatch._limits_reason_from_log",
        "tests/test_dispatch.py:deskops.integrate._collect_paths",
        "tests/test_lifecycle_seed_drift.py:deskops.lifecycle._check_against_package",
        "tests/test_resident_client.py:deskops.cli.main._fresh_containers",
        "tests/test_resident_client.py:deskops.cli.main._parser",
        "tests/test_review_command.py:deskops.services.review._sha",
    ],
    "modulos_sin_docstring": [
        "deskops/__main__.py",
        "deskops/about.py",
        "deskops/atom_tags.py",
        "deskops/bootstrap.py",
        "deskops/cli/commands/__init__.py",
        "deskops/cli/commands/atoms.py",
        "deskops/cli/commands/closeout.py",
        "deskops/cli/commands/config.py",
        "deskops/cli/commands/core.py",
        "deskops/cli/commands/desk.py",
        "deskops/cli/commands/doctor.py",
        "deskops/cli/commands/drawer.py",
        "deskops/cli/commands/drift.py",
        "deskops/cli/commands/faq.py",
        "deskops/cli/commands/graph.py",
        "deskops/cli/commands/issue.py",
        "deskops/cli/commands/materialize.py",
        "deskops/cli/commands/message.py",
        "deskops/cli/commands/operations.py",
        "deskops/cli/commands/promote.py",
        "deskops/cli/commands/repo.py",
        "deskops/cli/commands/retire.py",
        "deskops/cli/commands/runtime.py",
        "deskops/cli/commands/tags.py",
        "deskops/cli/main.py",
        "deskops/config.py",
        "deskops/constants.py",
        "deskops/graph/checks.py",
        "deskops/graph/self_reflection.py",
        "deskops/identity.py",
        "deskops/materializers/__init__.py",
        "deskops/materializers/atoms.py",
        "deskops/materializers/roles.py",
        "deskops/models/__init__.py",
        "deskops/models/atom.py",
        "deskops/models/base.py",
        "deskops/models/board.py",
        "deskops/models/faq.py",
        "deskops/models/inbox.py",
        "deskops/models/materialization.py",
        "deskops/models/pill.py",
        "deskops/models/repository.py",
        "deskops/models/ritual.py",
        "deskops/models/role.py",
        "deskops/models/run.py",
        "deskops/models/runtime_profile.py",
        "deskops/models/step.py",
        "deskops/models/task.py",
        "deskops/runtime/__init__.py",
        "deskops/runtime/initializer.py",
        "deskops/runtime/task.py",
        "deskops/specs/__init__.py",
        "deskops/specs/compiler.py",
        "deskops/workflow/next_actions.py",
    ],
}


def _archivos_py(raiz: Path) -> list[Path]:
    return sorted(p for p in raiz.rglob("*.py") if "__pycache__" not in p.parts)


def _rel(ruta: Path) -> str:
    return ruta.relative_to(ROOT).as_posix()


def _arbol(ruta: Path) -> ast.Module:
    return ast.parse(ruta.read_text(encoding="utf-8"))


def _funcion_que_contiene(arbol: ast.Module, nodo: ast.AST) -> str:
    """Nombre de la función más interna que contiene a ``nodo`` (``<module>`` si ninguna)."""
    mejor: ast.FunctionDef | ast.AsyncFunctionDef | None = None
    for otro in ast.walk(arbol):
        if not isinstance(otro, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        if otro.lineno <= nodo.lineno <= (otro.end_lineno or otro.lineno) and (
            mejor is None
            or (otro.end_lineno or otro.lineno) - otro.lineno < (mejor.end_lineno or mejor.lineno) - mejor.lineno
        ):
            mejor = otro
    return mejor.name if mejor is not None else "<module>"


def _clave(ruta: Path, arbol: ast.Module, nodo: ast.AST) -> str:
    return f"{_rel(ruta)}:{_funcion_que_contiene(arbol, nodo)}"


def _comparar_con_excepciones(regla: str, actuales: list[str]) -> None:
    """Falla por violación nueva no listada o por excepción que quedó vieja."""
    esperado = Counter(EXCEPCIONES[regla])
    encontrado = Counter(actuales)
    nuevas = sorted((encontrado - esperado).elements())
    viejas = sorted((esperado - encontrado).elements())
    assert not nuevas and not viejas, (
        f"{regla}: violaciones nuevas sin excepción: {nuevas}; excepciones viejas "
        f"(arreglar la violación y borrar su entrada en EXCEPCIONES): {viejas}"
    )


def _hallazgos_frontmatter() -> list[str]:
    hallazgos: list[str] = []
    for ruta in _archivos_py(PAQUETE):
        arbol = _arbol(ruta)
        for nodo in ast.walk(arbol):
            if isinstance(nodo, ast.Constant) and isinstance(nodo.value, str):
                if nodo.value.strip() == "---" or nodo.value.startswith("\\A---"):
                    hallazgos.append(_clave(ruta, arbol, nodo))
    return hallazgos


def _es_argv_a_sldb(nodo: ast.List | ast.Tuple) -> bool:
    valores = [
        elemento.value if isinstance(elemento, ast.Constant) and isinstance(elemento.value, str) else None
        for elemento in nodo.elts
    ]
    if valores and valores[0] == "sldb":
        return True
    return any(a == "-m" and b == "sldb" for a, b in zip(valores, valores[1:], strict=False))


def _hallazgos_subprocess_a_sldb() -> list[str]:
    hallazgos: list[str] = []
    for ruta in _archivos_py(PAQUETE):
        arbol = _arbol(ruta)
        for nodo in ast.walk(arbol):
            if isinstance(nodo, (ast.List, ast.Tuple)) and _es_argv_a_sldb(nodo):
                hallazgos.append(_clave(ruta, arbol, nodo))
            elif isinstance(nodo, ast.Call) and "subprocess" in ast.unparse(nodo.func):
                for arg in nodo.args:
                    if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                        tokens = arg.value.split()
                        if tokens and (
                            tokens[0] == "sldb"
                            or "sldb" in [t for t, p in zip(tokens, tokens[1:], strict=False) if p == "-m"]
                        ):
                            hallazgos.append(_clave(ruta, arbol, nodo))
    return hallazgos


def _hallazgos_include_linked_false() -> list[str]:
    hallazgos: list[str] = []
    for ruta in _archivos_py(PAQUETE):
        arbol = _arbol(ruta)
        for nodo in ast.walk(arbol):
            if isinstance(nodo, ast.Call) and any(
                keyword.arg == "include_linked"
                and isinstance(keyword.value, ast.Constant)
                and keyword.value.value is False
                for keyword in nodo.keywords
            ):
                hallazgos.append(_clave(ruta, arbol, nodo))
    return hallazgos


def _hallazgos_tests_importan_privadas() -> list[str]:
    hallazgos: list[str] = []
    for ruta in _archivos_py(TESTS):
        arbol = _arbol(ruta)
        for nodo in ast.walk(arbol):
            if not isinstance(nodo, ast.ImportFrom) or not nodo.module:
                continue
            if nodo.module != "deskops" and not nodo.module.startswith("deskops."):
                continue
            for alias in nodo.names:
                if alias.name.startswith("_") and not alias.name.startswith("__"):
                    hallazgos.append(f"{_rel(ruta)}:{nodo.module}.{alias.name}")
    return hallazgos


def _hallazgos_modulos_sin_docstring() -> list[str]:
    hallazgos: list[str] = []
    for ruta in _archivos_py(PAQUETE):
        relativo = ruta.relative_to(PAQUETE)
        if any(parte.startswith("_") for parte in relativo.parts[:-1]):
            continue
        if ruta.name.startswith("_") and ruta.name not in ("__init__.py", "__main__.py"):
            continue
        if ast.get_docstring(_arbol(ruta)) is None:
            hallazgos.append(_rel(ruta))
    return hallazgos


def test_no_hay_parseo_de_frontmatter_fuera_de_sldb() -> None:
    _comparar_con_excepciones("frontmatter_fuera_de_sldb", _hallazgos_frontmatter())


def test_no_hay_subprocess_a_sldb() -> None:
    _comparar_con_excepciones("subprocess_a_sldb", _hallazgos_subprocess_a_sldb())


def test_no_hay_include_linked_false() -> None:
    _comparar_con_excepciones("include_linked_false", _hallazgos_include_linked_false())


def test_ningun_test_importa_funciones_privadas() -> None:
    _comparar_con_excepciones("tests_importan_privadas", _hallazgos_tests_importan_privadas())


def test_ningun_modulo_publico_sin_docstring() -> None:
    _comparar_con_excepciones("modulos_sin_docstring", _hallazgos_modulos_sin_docstring())
