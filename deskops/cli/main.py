"""Compat shim: ``deskops.cli.main`` moved to ``deskops.surfaces.cli.main`` (E1, surfaces).

Kept only because external consumers import this route (UIs/graph_ui tests).
New code imports ``deskops.surfaces.cli.main``.
"""

import sys as _sys

from deskops.surfaces.cli import main as _impl

_sys.modules[__name__] = _impl
