"""Compat shim: ``deskops.doc_access`` moved to ``deskops.core.doc_access`` (E1, core layer).

Kept only because external consumers import this route (UIs/graph_ui frontends and tests).
New code imports ``deskops.core.doc_access``.
"""

import sys as _sys

from deskops.core import doc_access as _impl

_sys.modules[__name__] = _impl
