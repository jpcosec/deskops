"""Compat shim: ``deskops.models`` moved to ``deskops.core.models`` (E1, core layer).

Kept only because external consumers import this route and because desk stores already
registered reference their models as ``deskops.models:<Name>`` (UIs/graph_ui; sldb
``resolve_model_ref``). New code imports ``deskops.core.models``.
"""

import sys as _sys

from deskops.core import models as _impl

_sys.modules[__name__] = _impl
