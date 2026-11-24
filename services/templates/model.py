"""Template pack model — the in-memory shape of stored template components.

Pydantic V2 models (AgentSmith rule: Pydantic V2 for all data models), no DB
and no RDF: the store (services/api/template_store.py)
converts rows to and from these, the projector turns them into RDF, and the
validator judges them. Element ids are immutable; IRIs derive from ids.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

COMPONENT_IRI_BASE = "http://ots.local/c/"


def element_iri(element_id: str) -> str:
    """IRI of a stored element (component, attribute, edge or axiom)."""
    return f"{COMPONENT_IRI_BASE}{element_id}"


def element_id_from_iri(iri: str) -> str | None:
    if iri.startswith(COMPONENT_IRI_BASE):
        return iri[len(COMPONENT_IRI_BASE) :]
    return None


class Component(BaseModel):
    id: str
    pattern: str
    key: str
    label: str
    definition: str | None = None
    args: dict[str, Any] = Field(default_factory=dict)
    source_ref: str | None = None


class Attribute(BaseModel):
    id: str
    component_id: str
    key: str
    label: str
    datatype: str
    definition: str | None = None
    unit: str | None = None
    is_key: bool = False
    min_cardinality: int | None = None
    max_cardinality: int | None = None


class Edge(BaseModel):
    id: str
    pattern: str
    from_id: str
    to_id: str
    label: str | None = None
    args: dict[str, Any] = Field(default_factory=dict)
    source_ref: str | None = None


class Axiom(BaseModel):
    """OWL the typed tables don't model.

    form "ottr": `pattern` + `args`, where each arg is {"ref": <element id>} or
    {"iri": <external IRI>}.
    form "turtle": raw Turtle in `turtle`, with OTS element IRIs written as
    {{ref:<element id>}} placeholders.
    """

    id: str
    form: str
    anchor_id: str | None = None
    pattern: str | None = None
    args: dict[str, Any] = Field(default_factory=dict)
    turtle: str | None = None
    plain_language: str | None = None
    status: str = "active"
    source_ref: str | None = None


class Pack(BaseModel):
    id: str
    name: str
    layer: str
    version: int = 1
    status: str = "draft"
    source: str | None = None
    source_version: str | None = None
    licence: str | None = None
    # A person's recorded check of the licence. The licence text is a note,
    # including when it says to verify the terms. Empty means not verified.
    licence_verified_at: str | None = None
    # True when the stream mapping file that built this pack still carries
    # the agent draft marker. False is not a review.
    mapping_draft: bool = False
    attribution: str | None = None
    dependencies: list[str] = Field(default_factory=list)
    components: list[Component] = Field(default_factory=list)
    attributes: list[Attribute] = Field(default_factory=list)
    edges: list[Edge] = Field(default_factory=list)
    axioms: list[Axiom] = Field(default_factory=list)

    def element_ids(self) -> set[str]:
        return (
            {c.id for c in self.components}
            | {a.id for a in self.attributes}
            | {e.id for e in self.edges}
            | {x.id for x in self.axioms}
        )


PACK_LAYERS = ("metamodel", "alignment", "core", "industry", "binding")
PACK_STATUSES = ("draft", "published")
AXIOM_FORMS = ("ottr", "turtle")
AXIOM_STATUSES = ("active", "needs_review", "opaque")
