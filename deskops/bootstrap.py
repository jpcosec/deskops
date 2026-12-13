"""Compat shim: ``deskops.bootstrap`` moved to ``deskops.ops.bootstrap`` (E1, ops layer).

Kept only because external consumers import this route (scion hooks import
``SLDBBootstrap`` from here; UIs/graph_ui tests too).
New code imports ``deskops.ops.bootstrap``.
"""

import sys as _sys

from deskops.ops import bootstrap as _impl

_sys.modules[__name__] = _impl
