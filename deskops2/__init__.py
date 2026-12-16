"""deskops2: the desk workflow core as sldb data, over ``sldb.api`` only."""

from .desk import init_desk
from .documents import create, read, resolve, update_field
from .models.registry import MODEL_REFS, PLUGIN, package_declaration

__all__ = ["MODEL_REFS", "PLUGIN", "create", "init_desk", "package_declaration", "read", "resolve", "update_field"]
