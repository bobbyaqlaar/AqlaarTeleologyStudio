"""The template pattern catalog, loaded from patterns/ots.stottr (catalog.py).

ots.stottr is the one definition of patterns. Everything here derives from it:
signatures come from maplib's parsed templates; the node kinds, edge endpoint
rules and axiom phrases below are keyed by pattern name and pinned to the
catalog by services/api/tests/test_template_patterns.py, which parses the
.stottr file and fails on any pattern without its rule.
"""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel, ConfigDict

PATTERN_NS = "http://ots.local/tpl/0.1/"
PATTERNS_DIR = Path(__file__).resolve().parent / "patterns"
STOTTR_PATH = PATTERNS_DIR / "ots.stottr"
METAMODEL_PATH = PATTERNS_DIR / "metamodel.ttl"
SHAPES_PATH = PATTERNS_DIR / "shapes.ttl"

XSD = "http://www.w3.org/2001/XMLSchema#"

# Pattern name → component kind (node patterns).
NODE_KINDS: dict[str, str] = {
    "Capability": "capability",
    "Activity": "activity",
    "Role": "role",
    "System": "system",
    "EntityType": "entity",
    "KPI": "kpi",
    "Goal": "goal",
    "ValueStream": "value_stream",
}

# Edge pattern name → (allowed source kinds, allowed target kinds).
EDGE_RULES: dict[str, tuple[frozenset[str], frozenset[str]]] = {
    # Activities decompose into activities (APQC L5 under L4; VDI 3682 process
    # decomposition), capabilities into capabilities or activities.
    "PartOf": (
        frozenset({"capability", "activity"}),
        frozenset({"capability", "activity"}),
    ),
    "Next": (frozenset({"activity"}), frozenset({"activity"})),
    "Decision": (frozenset({"activity"}), frozenset({"activity"})),
    "Input": (frozenset({"activity"}), frozenset({"entity"})),
    "Output": (frozenset({"activity"}), frozenset({"entity"})),
    "PerformedBy": (frozenset({"activity"}), frozenset({"role"})),
    "UsesSystem": (frozenset({"activity"}), frozenset({"system"})),
    "Measures": (
        frozenset({"kpi"}),
        frozenset({"activity", "capability", "entity"}),
    ),
    "Targets": (frozenset({"goal"}), frozenset({"kpi"})),
    "SubtypeOf": (frozenset({"entity"}), frozenset({"entity"})),
    "Relationship": (frozenset({"entity"}), frozenset({"entity"})),
    "Includes": (frozenset({"value_stream"}), frozenset({"capability", "activity"})),
}

# Axiom pattern name → plain-language phrase ({param} = referenced label).
AXIOM_PHRASES: dict[str, str] = {
    "SubClassOf": "Every {sub} is a {super}.",
    "EquivalentClass": "{cls} means the same as {other}.",
    "DisjointWith": "Nothing is both a {cls} and a {other}.",
    "SomeValuesFrom": "Every {cls} has at least one {prop} that is a {filler}.",
    "AllValuesFrom": "Every {prop} of a {cls} is a {filler}.",
    "InverseOf": "{prop} is the inverse of {inverse}.",
}

ATTRIBUTE_PATTERN = "Attribute"

# Patterns only the projector instantiates; pack authors never name them.
INTERNAL_PATTERNS = frozenset({"EdgeNode", "MinCardinality", "MaxCardinality"})

# Parameters every node pattern carries in dedicated Component fields.
NODE_FIELD_PARAMS = ("iri", "key", "label", "definition", "sourceRef")
# Parameters every edge pattern carries in dedicated Edge fields.
EDGE_FIELD_PARAMS = ("edge", "from", "to", "sourceRef")

ATTRIBUTE_DATATYPES = frozenset(
    f"{XSD}{name}"
    for name in (
        "string",
        "integer",
        "decimal",
        "boolean",
        "date",
        "dateTime",
        "anyURI",
        "duration",
    )
)


class Param(BaseModel):
    model_config = ConfigDict(frozen=True)

    name: str
    kind: str  # "iri" | "literal" | "blank"
    datatype: str | None  # xsd IRI for literals
    optional: bool


class Signature(BaseModel):
    model_config = ConfigDict(frozen=True)

    name: str
    iri: str
    params: tuple[Param, ...]

    def param(self, name: str) -> Param | None:
        return next((p for p in self.params if p.name == name), None)


def pattern_iri(name: str) -> str:
    return f"{PATTERN_NS}{name}"


def pattern_name(iri: str) -> str | None:
    if iri.startswith(PATTERN_NS):
        return iri[len(PATTERN_NS) :]
    return None


def stottr_text() -> str:
    return STOTTR_PATH.read_text(encoding="utf-8")


_LITERAL_TYPE = re.compile(r'Literal\("([^"]+)"\)')


def _param_from_maplib(parameter) -> Param:  # noqa: ANN001 — maplib type
    rdf_type = str(parameter.rdf_type)
    literal = _LITERAL_TYPE.search(rdf_type)
    if literal:
        kind, datatype = "literal", literal.group(1)
    elif "BlankNode" in rdf_type:
        kind, datatype = "blank", None
    else:
        kind, datatype = "iri", None
    return Param(
        name=parameter.variable.name,
        kind=kind,
        datatype=datatype,
        optional=bool(parameter.optional),
    )


@lru_cache(maxsize=1)
def signatures() -> dict[str, Signature]:
    """Pattern name → signature, parsed from ots.stottr by maplib."""
    from maplib import Model

    model = Model()
    model.add_template(stottr_text())
    result: dict[str, Signature] = {}
    for template in model.get_templates():
        iri = (
            str(template.iri.iri) if hasattr(template.iri, "iri") else str(template.iri)
        )
        iri = iri.strip("<>")
        name = pattern_name(iri)
        if name is None:
            continue
        result[name] = Signature(
            name=name,
            iri=iri,
            params=tuple(_param_from_maplib(p) for p in template.parameters),
        )
    return result


def node_kind(pattern: str) -> str | None:
    name = pattern_name(pattern)
    return NODE_KINDS.get(name) if name else None


def edge_rule(pattern: str) -> tuple[frozenset[str], frozenset[str]] | None:
    name = pattern_name(pattern)
    return EDGE_RULES.get(name) if name else None


def is_axiom_pattern(pattern: str | None) -> bool:
    name = pattern_name(pattern) if pattern else None
    return name in AXIOM_PHRASES


def node_extra_params(pattern: str) -> tuple[Param, ...]:
    sig = signatures()[pattern_name(pattern) or ""]
    return tuple(p for p in sig.params if p.name not in NODE_FIELD_PARAMS)


def edge_extra_params(pattern: str) -> tuple[Param, ...]:
    """Edge args beyond from/to/sourceRef. `label` maps to Edge.label."""
    sig = signatures()[pattern_name(pattern) or ""]
    return tuple(p for p in sig.params if p.name not in EDGE_FIELD_PARAMS)
