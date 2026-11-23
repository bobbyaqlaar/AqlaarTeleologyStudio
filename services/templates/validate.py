"""validate_pack — the one structural verdict on a template pack.

The store calls it before any write, the projector before emitting RDF, and the
CLI on pack files. Every issue names the element id it concerns.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence

from pydantic import BaseModel, ConfigDict
from rdflib import Graph

from services.api.function_units import FUNCTION_UNITS
from services.templates import catalog
from services.templates.axioms import (
    PLACEHOLDER,
    arg_iri,
    axiom_refs,
    substitute_placeholders,
)
from services.templates.model import (
    AXIOM_FORMS,
    AXIOM_STATUSES,
    Axiom,
    PACK_LAYERS,
    PACK_STATUSES,
    Pack,
)

# Element and pack ids become IRIs (http://ots.local/c/<id>): restrict them to
# characters that are safe unescaped in an IRI path segment.
ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]*$")
# External IRIs accepted in axiom arguments: absolute, and free of characters an
# IRI may not contain.
EXTERNAL_IRI = re.compile(r"^(?:https?|urn):[^\s<>\"{}|\\^`]+$")

# Relationship edges may carry cardinality in args; the projector emits them as
# separate MinCardinality / MaxCardinality instances (see ots.stottr header).
RELATIONSHIP_CARDINALITY_ARGS = ("minCardinality", "maxCardinality")


class PackIssue(BaseModel):
    model_config = ConfigDict(frozen=True)

    code: str
    element_id: str | None
    message: str

    def __str__(self) -> str:
        where = f" [{self.element_id}]" if self.element_id else ""
        return f"{self.code}{where}: {self.message}"


def _text(value: str | None) -> bool:
    """True for a non-blank string (whitespace-only counts as missing)."""
    return bool(value and value.strip())


def _literal_ok(value: object, datatype: str | None) -> bool:
    xsd = catalog.XSD
    if datatype in (f"{xsd}integer", f"{xsd}nonNegativeInteger"):
        ok = isinstance(value, int) and not isinstance(value, bool)
        return ok and (datatype != f"{xsd}nonNegativeInteger" or value >= 0)
    if datatype == f"{xsd}boolean":
        return isinstance(value, bool)
    return isinstance(value, str)


def _check_args(
    issues: list[PackIssue],
    element_id: str,
    args: Mapping[str, object],
    params: Sequence[catalog.Param],
    extra_allowed: Iterable[str] = (),
) -> None:
    by_name = {p.name: p for p in params}
    allowed = set(by_name) | set(extra_allowed)
    for name in args:
        if name not in allowed:
            issues.append(
                PackIssue(
                    code="unknown_arg",
                    element_id=element_id,
                    message=f"argument '{name}' is not a parameter of this pattern",
                )
            )
    for param in params:
        value = args.get(param.name)
        if value is None:
            if not param.optional:
                issues.append(
                    PackIssue(
                        code="missing_arg",
                        element_id=element_id,
                        message=f"required argument '{param.name}' is missing",
                    )
                )
            continue
        if isinstance(value, str) and not value.strip():
            issues.append(
                PackIssue(
                    code="bad_arg" if param.optional else "missing_arg",
                    element_id=element_id,
                    message=f"argument '{param.name}' is empty",
                )
            )
            continue
        if param.name == "functionUnit" and value not in FUNCTION_UNITS:
            issues.append(
                PackIssue(
                    code="bad_arg",
                    element_id=element_id,
                    message=f"functionUnit '{value}' is not one of {sorted(FUNCTION_UNITS)}",
                )
            )
            continue
        if param.kind == "literal" and not _literal_ok(value, param.datatype):
            issues.append(
                PackIssue(
                    code="bad_arg",
                    element_id=element_id,
                    message=f"argument '{param.name}' must be {param.datatype}, got {value!r}",
                )
            )


def _check_pack_header(pack: Pack, issues: list[PackIssue]) -> None:
    if not _text(pack.id) or not _text(pack.name):
        issues.append(
            PackIssue(
                code="pack_header",
                element_id=pack.id or None,
                message="pack needs an id and a name",
            )
        )
    elif not ID_PATTERN.match(pack.id):
        issues.append(
            PackIssue(
                code="bad_id",
                element_id=pack.id,
                message="pack id may only use letters, digits and . _ : -",
            )
        )
    if pack.layer not in PACK_LAYERS:
        issues.append(
            PackIssue(
                code="pack_header",
                element_id=pack.id,
                message=f"layer must be one of {PACK_LAYERS}",
            )
        )
    if pack.status not in PACK_STATUSES:
        issues.append(
            PackIssue(
                code="pack_header",
                element_id=pack.id,
                message=f"status must be one of {PACK_STATUSES}",
            )
        )
    if pack.id in pack.dependencies:
        issues.append(
            PackIssue(
                code="dependency_cycle",
                element_id=pack.id,
                message="a pack cannot depend on itself",
            )
        )


def validate_pack(pack: Pack, dependencies: Sequence[Pack] = ()) -> list[PackIssue]:
    issues: list[PackIssue] = []
    _check_pack_header(pack, issues)

    supplied = {dep.id: dep for dep in dependencies}
    for dep_id in pack.dependencies:
        if dep_id not in supplied:
            issues.append(
                PackIssue(
                    code="dependency_missing",
                    element_id=pack.id,
                    message=f"dependency pack '{dep_id}' was not supplied",
                )
            )
    visible_deps = [supplied[d] for d in pack.dependencies if d in supplied]

    # ── element ids and keys ────────────────────────────────────────────────
    seen_ids: set[str] = set()
    for element_id in (
        [c.id for c in pack.components]
        + [a.id for a in pack.attributes]
        + [e.id for e in pack.edges]
        + [x.id for x in pack.axioms]
    ):
        if not element_id:
            issues.append(
                PackIssue(
                    code="missing_id",
                    element_id=None,
                    message="every element needs an id",
                )
            )
        elif not ID_PATTERN.match(element_id):
            issues.append(
                PackIssue(
                    code="bad_id",
                    element_id=element_id,
                    message="element id may only use letters, digits and . _ : -",
                )
            )
        elif element_id in seen_ids:
            issues.append(
                PackIssue(
                    code="duplicate_id",
                    element_id=element_id,
                    message="element id is used more than once",
                )
            )
        seen_ids.add(element_id)

    dep_element_ids = (
        set().union(*(dep.element_ids() for dep in visible_deps))
        if visible_deps
        else set()
    )
    for element_id in seen_ids & dep_element_ids:
        issues.append(
            PackIssue(
                code="duplicate_id",
                element_id=element_id,
                message="element id already exists in a dependency pack",
            )
        )

    # Component kinds visible to edges: this pack + dependency packs.
    kinds: dict[str, str] = {}
    for dep in visible_deps:
        for component in dep.components:
            kind = catalog.node_kind(component.pattern)
            if kind:
                kinds[component.id] = kind

    seen_keys: set[str] = set()
    for component in pack.components:
        kind = catalog.node_kind(component.pattern)
        if kind is None:
            issues.append(
                PackIssue(
                    code="unknown_pattern",
                    element_id=component.id,
                    message=f"'{component.pattern}' is not a node pattern",
                )
            )
            continue
        kinds[component.id] = kind
        if not _text(component.key) or not _text(component.label):
            issues.append(
                PackIssue(
                    code="missing_label",
                    element_id=component.id,
                    message="component needs a key and a label",
                )
            )
        if component.key in seen_keys:
            issues.append(
                PackIssue(
                    code="duplicate_key",
                    element_id=component.id,
                    message=f"key '{component.key}' is used more than once",
                )
            )
        seen_keys.add(component.key)
        _check_args(
            issues,
            component.id,
            component.args,
            catalog.node_extra_params(component.pattern),
        )

    # ── attributes ──────────────────────────────────────────────────────────
    seen_attribute_keys: set[tuple[str, str]] = set()
    own_component_ids = {c.id for c in pack.components}
    for attribute in pack.attributes:
        if (
            attribute.component_id not in own_component_ids
            or kinds.get(attribute.component_id) != "entity"
        ):
            issues.append(
                PackIssue(
                    code="attribute_owner",
                    element_id=attribute.id,
                    message=f"owner '{attribute.component_id}' is not an entity type in this pack",
                )
            )
        if not _text(attribute.key) or not _text(attribute.label):
            issues.append(
                PackIssue(
                    code="missing_label",
                    element_id=attribute.id,
                    message="attribute needs a key and a label",
                )
            )
        pair = (attribute.component_id, attribute.key)
        if pair in seen_attribute_keys:
            issues.append(
                PackIssue(
                    code="duplicate_key",
                    element_id=attribute.id,
                    message=f"attribute key '{attribute.key}' repeats on its entity",
                )
            )
        seen_attribute_keys.add(pair)
        if attribute.datatype not in catalog.ATTRIBUTE_DATATYPES:
            issues.append(
                PackIssue(
                    code="bad_datatype",
                    element_id=attribute.id,
                    message=f"datatype '{attribute.datatype}' is not supported",
                )
            )
        _check_cardinality(
            issues, attribute.id, attribute.min_cardinality, attribute.max_cardinality
        )

    # ── edges ───────────────────────────────────────────────────────────────
    part_of: dict[str, set[str]] = {}
    for edge in pack.edges:
        rule = catalog.edge_rule(edge.pattern)
        if rule is None:
            issues.append(
                PackIssue(
                    code="unknown_pattern",
                    element_id=edge.id,
                    message=f"'{edge.pattern}' is not an edge pattern",
                )
            )
            continue
        name = catalog.pattern_name(edge.pattern)
        sources, targets = rule
        for end, allowed, role in (
            (edge.from_id, sources, "source"),
            (edge.to_id, targets, "target"),
        ):
            kind = kinds.get(end)
            if kind is None:
                issues.append(
                    PackIssue(
                        code="dangling_endpoint",
                        element_id=edge.id,
                        message=f"{role} '{end}' is not a component in this pack or its dependencies",
                    )
                )
            elif kind not in allowed:
                issues.append(
                    PackIssue(
                        code="edge_kind_mismatch",
                        element_id=edge.id,
                        message=f"{name} {role} must be {sorted(allowed)}, '{end}' is {kind}",
                    )
                )
        extras = catalog.edge_extra_params(edge.pattern)
        label_param = next((p for p in extras if p.name == "label"), None)
        if (
            label_param is not None
            and not label_param.optional
            and not _text(edge.label)
        ):
            issues.append(
                PackIssue(
                    code="missing_arg",
                    element_id=edge.id,
                    message=f"{name} needs a label",
                )
            )
        if label_param is None and edge.label:
            issues.append(
                PackIssue(
                    code="unknown_arg",
                    element_id=edge.id,
                    message=f"{name} does not take a label",
                )
            )
        _check_args(
            issues,
            edge.id,
            edge.args,
            [p for p in extras if p.name != "label"],
            extra_allowed=RELATIONSHIP_CARDINALITY_ARGS
            if name == "Relationship"
            else (),
        )
        if name == "Relationship":
            _check_cardinality(
                issues,
                edge.id,
                edge.args.get("minCardinality"),
                edge.args.get("maxCardinality"),
            )
        if name == "PartOf":
            part_of.setdefault(edge.from_id, set()).add(edge.to_id)

    for component_id in _cycle_members(part_of):
        issues.append(
            PackIssue(
                code="part_of_cycle",
                element_id=component_id,
                message="PartOf edges form a cycle through this component",
            )
        )

    # ── axioms ──────────────────────────────────────────────────────────────
    resolvable = pack.element_ids() | dep_element_ids
    for axiom in pack.axioms:
        _check_axiom(issues, axiom, resolvable)

    return issues


def _check_cardinality(
    issues: list[PackIssue], element_id: str, low: object, high: object
) -> None:
    for value, label in ((low, "minimum"), (high, "maximum")):
        if value is not None and (
            not isinstance(value, int) or isinstance(value, bool) or value < 0
        ):
            issues.append(
                PackIssue(
                    code="bad_cardinality",
                    element_id=element_id,
                    message=f"{label} cardinality must be a non-negative integer",
                )
            )
            return
    if isinstance(low, int) and isinstance(high, int) and low > high:
        issues.append(
            PackIssue(
                code="bad_cardinality",
                element_id=element_id,
                message="minimum cardinality exceeds maximum",
            )
        )


def _cycle_members(graph: Mapping[str, set[str]]) -> list[str]:
    """Nodes on a directed cycle (iterative DFS; deterministic order)."""
    state: dict[str, int] = {}  # 1 = on stack, 2 = done
    on_cycle: set[str] = set()
    for root in sorted(graph):
        if state.get(root):
            continue
        stack: list[tuple[str, list[str]]] = [(root, sorted(graph.get(root, ())))]
        path = [root]
        state[root] = 1
        while stack:
            node, children = stack[-1]
            if children:
                child = children.pop(0)
                if state.get(child) == 1:
                    on_cycle.update(path[path.index(child) :])
                elif not state.get(child):
                    state[child] = 1
                    path.append(child)
                    stack.append((child, sorted(graph.get(child, ()))))
            else:
                state[node] = 2
                path.pop()
                stack.pop()
    return sorted(on_cycle)


def _check_axiom(issues: list[PackIssue], axiom: Axiom, resolvable: set[str]) -> None:
    if axiom.form not in AXIOM_FORMS:
        issues.append(
            PackIssue(
                code="axiom_form",
                element_id=axiom.id,
                message=f"form must be one of {AXIOM_FORMS}",
            )
        )
        return
    if axiom.status not in AXIOM_STATUSES:
        issues.append(
            PackIssue(
                code="axiom_status",
                element_id=axiom.id,
                message=f"status must be one of {AXIOM_STATUSES}",
            )
        )

    if axiom.form == "ottr":
        if not catalog.is_axiom_pattern(axiom.pattern):
            issues.append(
                PackIssue(
                    code="unknown_pattern",
                    element_id=axiom.id,
                    message=f"'{axiom.pattern}' is not an axiom pattern",
                )
            )
            return
        signature = catalog.signatures()[
            catalog.pattern_name(axiom.pattern or "") or ""
        ]
        params = [p for p in signature.params if p.name != "axiom"]
        names = {p.name for p in params}
        for name in axiom.args:
            if name not in names:
                issues.append(
                    PackIssue(
                        code="unknown_arg",
                        element_id=axiom.id,
                        message=f"argument '{name}' is not a parameter of this pattern",
                    )
                )
        for param in params:
            value = axiom.args.get(param.name)
            if value is None:
                issues.append(
                    PackIssue(
                        code="missing_arg",
                        element_id=axiom.id,
                        message=f"required argument '{param.name}' is missing",
                    )
                )
            elif arg_iri(value) is None:
                issues.append(
                    PackIssue(
                        code="bad_arg",
                        element_id=axiom.id,
                        message=f'argument \'{param.name}\' must be {{"ref": id}} or {{"iri": iri}}',
                    )
                )
            elif (
                isinstance(value, Mapping)
                and "iri" in value
                and not EXTERNAL_IRI.match(str(value["iri"]))
            ):
                issues.append(
                    PackIssue(
                        code="bad_arg",
                        element_id=axiom.id,
                        message=f"argument '{param.name}' is not an absolute IRI",
                    )
                )
        if axiom.turtle:
            issues.append(
                PackIssue(
                    code="axiom_form",
                    element_id=axiom.id,
                    message="an ottr axiom carries no Turtle",
                )
            )
    else:
        if axiom.pattern or axiom.args:
            issues.append(
                PackIssue(
                    code="axiom_form",
                    element_id=axiom.id,
                    message="a turtle axiom carries no pattern or args",
                )
            )
        if not axiom.turtle or not axiom.turtle.strip():
            issues.append(
                PackIssue(
                    code="axiom_turtle",
                    element_id=axiom.id,
                    message="a turtle axiom needs Turtle text",
                )
            )
        else:
            leftover = PLACEHOLDER.sub("", axiom.turtle)
            if "{{" in leftover:
                issues.append(
                    PackIssue(
                        code="axiom_placeholder",
                        element_id=axiom.id,
                        message="malformed {{ref:...}} placeholder",
                    )
                )
            else:
                try:
                    Graph().parse(
                        data=substitute_placeholders(axiom.turtle), format="turtle"
                    )
                except Exception as exc:  # rdflib raises several parser types
                    issues.append(
                        PackIssue(
                            code="axiom_turtle",
                            element_id=axiom.id,
                            message=f"Turtle does not parse: {exc}",
                        )
                    )

    for ref in sorted(axiom_refs(axiom)):
        if ref not in resolvable:
            issues.append(
                PackIssue(
                    code="axiom_dangling_ref",
                    element_id=axiom.id,
                    message=f"references '{ref}', which does not exist",
                )
            )
