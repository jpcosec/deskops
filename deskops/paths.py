"""Compat shim: ``deskops.paths`` moved to ``deskops.core.paths`` (E1, core).

Kept because specIR's synthetic deskops store (tests/conftest.py) reads the
package's data directory from here. New code imports ``deskops.core.paths``.
"""

import sys as _sys

from deskops.core import paths as _impl

_sys.modules[__name__] = _impl
