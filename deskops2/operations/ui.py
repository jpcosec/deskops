"""The ``ui`` operation: serve the desk UI over the generated HTTP surface (CLI only)."""

from __future__ import annotations

from .interface import _operation


@_operation(cli=("ui",), surfaces=("cli",))
def ui(*, root: str = ".", port: int = 8091) -> str:
    """Serve the desk UI and the operations over HTTP on 127.0.0.1 until interrupted."""
    from ..surfaces.http import serve

    return serve(root, port)
