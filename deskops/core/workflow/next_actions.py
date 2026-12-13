"""Mermaid rendering of the lifecycle graph for the workflow views."""

from __future__ import annotations

from deskops.core.lifecycle import COMPLETE, Transition


def _node_id(node: str) -> str:
    """The mermaid id of a lifecycle ritual: its suffix (``ritual-testing`` -> ``testing``)."""
    return node.removeprefix("ritual-") or node


def render_workflow_mermaid(nodes: list[str], transitions: list[Transition]) -> str:
    """Mermaid of the lifecycle graph: one node per ritual in ``nodes`` (plus ``complete``),
    one arrow per transition of the desk's graph, labelled with its relation type and
    condition. What a ritual asks for is its own ``RitualDoc`` text; this only draws edges."""
    by_node = {_node_id(node): _node_id(node) for node in nodes}
    lines = ["flowchart TD"]
    for node in nodes:
        lines.append(f'    {_node_id(node)}["{node.removeprefix("ritual-")}"]')
    lines.append(f'    {_node_id(COMPLETE)}["complete"]')
    for transition in transitions:
        source = by_node.get(_node_id(transition.source), _node_id(transition.source))
        target_node = COMPLETE if transition.terminal else transition.target
        target = by_node.get(_node_id(target_node), _node_id(target_node))
        label = transition.relation_type
        if transition.condition:
            label += f": {transition.condition}"
        lines.append(f'    {source} -->|"{label.replace(chr(34), chr(39))}"| {target}')
    return "\n".join(lines)
