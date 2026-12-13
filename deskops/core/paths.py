"""Locations of the deskops package and its packaged runtime data.

``package_pythonpath()`` is the directory that contains the ``deskops`` package.
It is the value sldb needs for model resolution and is valid both from an
editable checkout and from a regular (non-editable) install. ``data_path``
resolves files shipped as package data under ``deskops/data/`` in both layouts
(this module lives in ``deskops/core/``, so the package dir is its parent).
"""

from __future__ import annotations

from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent.parent


def package_pythonpath() -> str:
    """The directory containing the ``deskops`` package."""
    return str(PACKAGE_DIR.parent)


def data_path(*parts: str) -> Path:
    """A path inside the installed package, used for packaged runtime data."""
    return PACKAGE_DIR.joinpath(*parts)


#: The declaration of the desk package ships; its ``file:`` seeds are relative to ``deskops/data/``.
DESK_DECLARATION_PATH = data_path("data", "desk_declaration.yaml")
DESK_DATA_PATH = data_path("data")
