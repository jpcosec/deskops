"""Compat shim: ``deskops.models`` moved to ``deskops.core.models`` (E1, core layer).

Se mantiene solo porque los .sldb/store.yaml de los repos consumidores declaran
model_ref ``deskops.models:<Doc>``; ver MIGRATE.md. Se borra cuando ningún store
lo declare. New code imports ``deskops.core.models``.
"""

import sys as _sys

from deskops.core import models as _impl

_sys.modules[__name__] = _impl
