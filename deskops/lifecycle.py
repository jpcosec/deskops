"""Compat shim: ``deskops.lifecycle`` moved to ``deskops.core.lifecycle`` (E1, core layer).

Kept only because external consumers import this route (scion hooks import
``write_lifecycle_graph`` from here; UIs/graph_ui use ``deskops.lifecycle``).
New code imports ``deskops.core.lifecycle``.
"""

import sys as _sys

from deskops.core import lifecycle as _impl

_sys.modules[__name__] = _impl
