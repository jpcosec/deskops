"""Operaciones de lectura del enrutado: qué modelo toca a un rol y cómo están las cuentas."""

from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from typing import Any

from ..documents import address, read
from ..enrutado.catalogo import CatalogoNoDisponible, inventario_pi, listar_pi
from ..enrutado.decision import ROLES, SinCandidatos, config_de, cuentas_de, decidir
from .despacho import _executor_vendor
from .interface import OperationError, _operation, _task_row


@_operation(cli=("route", "explain"), surfaces=("cli",))
def route_explain(rol: str, *, task: str = "", root: str = ".") -> dict[str, Any]:
    """Explain which provider and model a role (revisor, executor, tester) gets now, and why.

    executor and tester need ``task``; the tester skips the vendor of that task's executor run.
    """
    root_path = Path(root).resolve()
    if rol not in ROLES:
        raise OperationError(f"rol must be one of {', '.join(ROLES)}, got {rol!r}")
    task_data, vendor = None, None
    if rol != "revisor":
        if not task.strip():
            raise OperationError("falta --task")
        row = _task_row(root, task)
        task_data = read(root, address(row["model"], row["name"]))
        if rol == "tester":
            vendor = _executor_vendor(root_path, row)
    try:
        return decidir(root_path, rol, task_data, excluir_vendor=vendor).como_dict()
    except (CatalogoNoDisponible, SinCandidatos) as exc:
        raise OperationError(str(exc)) from exc


@_operation(cli=("route", "accounts"), surfaces=("cli",))
def route_accounts(*, root: str = ".") -> dict[str, Any]:
    """Show the model accounts: billing class, blocks and usage of each provider pi knows."""
    try:
        inventario = inventario_pi(listar_pi())
    except CatalogoNoDisponible as exc:
        raise OperationError(str(exc)) from exc
    cuentas = asdict(cuentas_de(inventario, config_de(Path(root).resolve())))
    for bloqueo in cuentas["bloqueos"]:
        bloqueo["hasta"] = bloqueo["hasta"].isoformat() if bloqueo["hasta"] else None
    return cuentas
