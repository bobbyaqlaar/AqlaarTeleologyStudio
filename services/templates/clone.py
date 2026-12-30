"""A pack rewritten as one engagement's own copy (PB-140).

Only ids change: every element, and every reference to one, gets the
engagement's prefix. A reference into another pack therefore resolves to that
pack's copy in the same engagement. Pure: the store writes the result.

Design: .agent-rfc/designs/pb-140-clone-pack.md
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from services.templates.axioms import PLACEHOLDER
from services.templates.model import Axiom, Pack


def clone_id(engagement_id: str, template_id: str) -> str:
    return f"{engagement_id}.{template_id}"


def clone_of(pack: Pack, engagement_id: str) -> Pack:
    """Elements keep their order, so the result can be zipped with `pack`.
    `dependencies` still names template packs: it is lineage, not a reference."""

    def own(template_id: str) -> str:
        return clone_id(engagement_id, template_id)

    def own_arg(value: Any) -> Any:
        if isinstance(value, Mapping) and isinstance(value.get("ref"), str):
            return {**value, "ref": own(value["ref"])}
        return value

    def own_axiom(axiom: Axiom) -> Axiom:
        return axiom.model_copy(
            update={
                "id": own(axiom.id),
                "anchor_id": axiom.anchor_id and own(axiom.anchor_id),
                "args": {name: own_arg(value) for name, value in axiom.args.items()},
                "turtle": axiom.turtle
                and PLACEHOLDER.sub(
                    lambda found: f"{{{{ref:{own(found.group(1))}}}}}", axiom.turtle
                ),
            }
        )

    return pack.model_copy(
        update={
            "id": own(pack.id),
            "components": [
                c.model_copy(update={"id": own(c.id)}) for c in pack.components
            ],
            "attributes": [
                a.model_copy(
                    update={"id": own(a.id), "component_id": own(a.component_id)}
                )
                for a in pack.attributes
            ],
            "edges": [
                e.model_copy(
                    update={
                        "id": own(e.id),
                        "from_id": own(e.from_id),
                        "to_id": own(e.to_id),
                    }
                )
                for e in pack.edges
            ],
            "axioms": [own_axiom(x) for x in pack.axioms],
        }
    )
