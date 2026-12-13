"""Extensión mínima de deskops sobre el servidor MCP de sldb: dos herramientas de sonda.

Sirve para verificar los comandos cliente de FastMCP (`call`, `generate-cli`, `inspect`,
`install`) contra `sldb mcp --extension deskops.surfaces.mcp_extension:register`. No es la superficie
de operaciones real de deskops; solo prueba el punto de extensión (`register(server, context)`).
"""

from __future__ import annotations

from typing import Any

import sldb.api as api


def register(server: Any, context: Any) -> None:
    """Registra las dos herramientas de sonda en el servidor de sldb que le pasa `context`."""

    @server.tool()
    def deskops_probe_ping(message: str = "deskops") -> dict[str, Any]:
        """Devuelve `message` junto al nivel y el actor con los que arrancó el servidor."""
        return {"pong": message, "level": context.level, "actor": context.actor}

    @server.tool()
    def deskops_probe_models() -> dict[str, Any]:
        """Cuenta los modelos registrados en el store que sirve esta extensión."""
        models = [entry.name for entry in api.registered_models(context.store_path)]
        return {"models": models, "total": len(models)}
