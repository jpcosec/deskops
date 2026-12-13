"""Compat shim: ``deskops.cli.thin`` moved to ``deskops.surfaces.cli.thin`` (E1, surfaces).

Kept because every ``deskops`` console script installed before E1 imports
``deskops.cli.thin:main``; without it those installs stop working until reinstalled.
New code and the entry point use ``deskops.surfaces.cli.thin``.
"""

import sys as _sys

from deskops.surfaces.cli import thin as _impl

_sys.modules[__name__] = _impl
