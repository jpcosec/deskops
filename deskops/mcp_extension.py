"""Compat shim: ``deskops.mcp_extension`` moved to ``deskops.surfaces.mcp_extension`` (E1, surfaces).

Kept only because the sldb extension point is loaded by dotted path
(``deskops.mcp_extension:register``) from outside this package.
New code imports ``deskops.surfaces.mcp_extension``.
"""

import sys as _sys

from deskops.surfaces import mcp_extension as _impl

_sys.modules[__name__] = _impl
