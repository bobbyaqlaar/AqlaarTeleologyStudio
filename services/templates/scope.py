"""What a value stream contains — the one resolver of stream scope.

A ValueStream Includes capability/activity subtree roots; each Includes edge
carries the stream's default function unit for that subtree and a maxLevel.
The scope is every PartOf descendant of those roots (roots included) whose
level is at most maxLevel, in PCF code order. Used by the baseline check (S2)
and by engagement cloning (S7).
"""

from __future__ import annotations

from collections.abc import Sequence

from pydantic import BaseModel, ConfigDict

from services.templates import catalog
from services.templates.model import Component, Pack


class ScopedElement(BaseModel):
    model_config = ConfigDict(frozen=True)

    component: Component
    function_unit: str


def value_streams(pack: Pack) -> list[Component]:
    return [
        c for c in pack.components if catalog.node_kind(c.pattern) == "value_stream"
    ]


def _code_order(component: Component) -> tuple:
    """Numeric PCF code order; every key part is (rank, value) so ints, text and
    code-less components never get compared with each other directly."""
    code = component.args.get("code")
    if isinstance(code, str):
        return tuple((0, int(p)) if p.isdigit() else (1, p) for p in code.split("."))
    return ((2, component.key),)


def resolve_stream(
    pack: Pack, stream_id: str, dependencies: Sequence[Pack] = ()
) -> list[ScopedElement]:
    """Scope of the ValueStream component `stream_id`.

    Raises KeyError if the stream is unknown, ValueError if an included root
    or a descendant lacks a level (the scope would otherwise be guessed)."""
    components = {c.id: c for p in (*dependencies, pack) for c in p.components}
    stream = components.get(stream_id)
    if stream is None or catalog.node_kind(stream.pattern) != "value_stream":
        raise KeyError(stream_id)

    children: dict[str, list[Component]] = {}
    for source in (*dependencies, pack):
        for edge in source.edges:
            if (
                catalog.pattern_name(edge.pattern) == "PartOf"
                and edge.from_id in components
            ):
                children.setdefault(edge.to_id, []).append(components[edge.from_id])
    for kids in children.values():
        kids.sort(key=_code_order)

    includes = sorted(
        (
            e
            for e in pack.edges
            if catalog.pattern_name(e.pattern) == "Includes" and e.from_id == stream_id
        ),
        key=lambda e: (e.args.get("sequence", 0), e.id),
    )
    scoped: list[ScopedElement] = []
    for edge in includes:
        root = components.get(edge.to_id)
        if root is None:
            raise KeyError(edge.to_id)
        max_level = edge.args["maxLevel"]
        function_unit = edge.args["functionUnit"]
        stack = [root]
        ordered: list[Component] = []
        while stack:
            node = stack.pop()
            level = node.args.get("level")
            if not isinstance(level, int):
                raise ValueError(
                    f"component '{node.id}' has no level; stream scope needs one"
                )
            if level > max_level:
                continue
            ordered.append(node)
            stack.extend(reversed(children.get(node.id, [])))
        for component in sorted(ordered, key=_code_order):
            scoped.append(
                ScopedElement(component=component, function_unit=function_unit)
            )
    return scoped
