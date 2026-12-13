"""Compat shim: ``deskops.cli.commands.view`` moved to ``deskops.surfaces.cli.commands.view`` (E1, surfaces).

Kept only because external consumers import this route (UIs/graph_ui tests import ``project`` from here).
New code imports ``deskops.surfaces.cli.commands.view``.
"""

import sys as _sys

from deskops.surfaces.cli.commands import view as _impl

_sys.modules[__name__] = _impl
