"""Compat shim: ``deskops.cli`` moved to ``deskops.surfaces.cli`` (E1, surfaces layer).

Kept only because external consumers import this route (UIs/graph_ui tests import
``deskops.cli.main`` and ``deskops.cli.commands.view``). New code imports
``deskops.surfaces.cli``.
"""
