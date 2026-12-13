"""Core layer of deskops: models, lifecycle, gates and desk documents, without effects on the world.

It may import only ``sldb``, ``pydantic`` and the standard library (layer contract in
``desk/drawer/plans/deskops-plugin-de-sldb/capas.md``). Effects (git, subprocesses, runtime
launchers) live in ``deskops.runtime`` and are injected by ``deskops.operations``.
"""
