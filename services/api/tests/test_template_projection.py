"""Projection contract for template packs (no database).

The mini P2P fixture must project to a graph isomorphic with the reviewed
golden Turtle; every validation rule and the SHACL gate must be able to fail.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest
from rdflib import RDFS, Graph, Literal, URIRef
from rdflib.compare import isomorphic
from typer.testing import CliRunner

from services.api.tests.template_fixtures import (
    GOLDEN_FILE,
    PACK_FILE,
    mini_raw,
    split_entities_and_flows,
)
from services.templates.axioms import render_plain_language
from services.templates.cli import app
from services.templates.model import element_iri
from services.templates.pack_file import (
    PackFileError,
    content_json,
    pack_from_dict,
    pack_to_dict,
    read_pack,
)
from services.templates.projector import ProjectionError, project
from services.templates.validate import validate_pack


def _raw() -> dict:
    return mini_raw()


def _find(items: list[dict], element_id: str) -> dict:
    return next(item for item in items if item["id"] == element_id)


def test_fixture_is_valid() -> None:
    assert validate_pack(read_pack(PACK_FILE)) == []


def test_projection_matches_golden_turtle() -> None:
    graph = project(read_pack(PACK_FILE))
    golden = Graph().parse(GOLDEN_FILE, format="turtle")
    assert len(graph) == len(golden) > 200
    assert isomorphic(graph, golden)


def test_pack_file_round_trip_keeps_content_including_zero_cardinality() -> None:
    pack = read_pack(PACK_FILE)
    again = pack_from_dict(pack_to_dict(pack))
    assert content_json(again) == content_json(pack)
    amount = next(a for a in again.attributes if a.id == "attr-po-amount")
    assert amount.min_cardinality == 0


def _mutate_unknown_component_pattern(raw: dict) -> None:
    _find(raw["components"], "sys-erp")["pattern"] = "Nope"


def _mutate_decision_without_condition(raw: dict) -> None:
    _find(raw["edges"], "e-dec-approve-po")["args"] = {}


def _mutate_bad_level(raw: dict) -> None:
    _find(raw["components"], "cap-p2p")["args"]["level"] = "two"


def _mutate_unknown_arg(raw: dict) -> None:
    _find(raw["components"], "act-po")["args"] = {"colour": "blue"}


def _mutate_dangling_endpoint(raw: dict) -> None:
    _find(raw["edges"], "e-sys-po")["to"] = "sys-missing"


def _mutate_edge_kind(raw: dict) -> None:
    _find(raw["edges"], "e-in-pay-invoice")["from"] = "ent-po"


def _mutate_part_of_cycle(raw: dict) -> None:
    raw["components"].append(
        {"id": "cap-b", "pattern": "Capability", "key": "cap:b", "label": "B"}
    )
    raw["edges"].append(
        {"id": "e-cyc-1", "pattern": "PartOf", "from": "cap-p2p", "to": "cap-b"}
    )
    raw["edges"].append(
        {"id": "e-cyc-2", "pattern": "PartOf", "from": "cap-b", "to": "cap-p2p"}
    )


def _mutate_duplicate_key(raw: dict) -> None:
    _find(raw["components"], "act-pay")["key"] = "p2p:issue-po"


def _mutate_duplicate_id(raw: dict) -> None:
    _find(raw["edges"], "e-sys-pay")["id"] = "e-sys-po"


def _mutate_missing_label(raw: dict) -> None:
    _find(raw["components"], "role-ap")["label"] = ""


def _mutate_attribute_owner(raw: dict) -> None:
    _find(raw["attributes"], "attr-supplier-name")["componentId"] = "act-po"


def _mutate_bad_datatype(raw: dict) -> None:
    _find(raw["attributes"], "attr-supplier-name")["datatype"] = "money"


def _mutate_bad_cardinality(raw: dict) -> None:
    attribute = _find(raw["attributes"], "attr-supplier-id")
    attribute["minCardinality"], attribute["maxCardinality"] = 3, 1


def _mutate_relationship_without_label(raw: dict) -> None:
    _find(raw["edges"], "rel-invoice-po").pop("label")


def _mutate_axiom_dangling_ref(raw: dict) -> None:
    _find(raw["axioms"], "ax-invoice-refers-po")["args"]["filler"] = {
        "ref": "ent-missing"
    }


def _mutate_axiom_bad_arg(raw: dict) -> None:
    _find(raw["axioms"], "ax-invoice-refers-po")["args"]["filler"] = "ent-po"


def _mutate_axiom_unknown_pattern(raw: dict) -> None:
    _find(raw["axioms"], "ax-invoice-refers-po")["pattern"] = "Activity"


def _mutate_turtle_placeholder_missing(raw: dict) -> None:
    _find(raw["axioms"], "ax-po-not-invoice")["turtle"] = (
        "{{ref:ent-po}} <http://www.w3.org/2002/07/owl#disjointWith> {{ref:ent-gone}} ."
    )


def _mutate_turtle_unparseable(raw: dict) -> None:
    _find(raw["axioms"], "ax-po-not-invoice")["turtle"] = "{{ref:ent-po}} is not turtle"


def _mutate_ottr_axiom_with_turtle(raw: dict) -> None:
    _find(raw["axioms"], "ax-invoice-refers-po")["turtle"] = "<a> <b> <c> ."


def _mutate_missing_dependency(raw: dict) -> None:
    raw["dependencies"] = ["core-entities"]


def _mutate_bad_layer(raw: dict) -> None:
    raw["layer"] = "misc"


def _mutate_id_unsafe_for_iri(raw: dict) -> None:
    _find(raw["components"], "sys-erp")["id"] = "sys erp"
    _find(raw["edges"], "e-sys-po")["to"] = "sys erp"
    _find(raw["edges"], "e-sys-pay")["to"] = "sys erp"


def _mutate_axiom_external_iri_not_absolute(raw: dict) -> None:
    _find(raw["axioms"], "ax-invoice-refers-po")["args"]["filler"] = {
        "iri": "not an iri"
    }


def _mutate_empty_required_string(raw: dict) -> None:
    _find(raw["edges"], "e-dec-approve-po")["args"] = {"condition": " "}


def _mutate_missing_datatype(raw: dict) -> None:
    _find(raw["attributes"], "attr-supplier-name").pop("datatype")


def _mutate_blank_label(raw: dict) -> None:
    _find(raw["components"], "role-ap")["label"] = "   "


def _mutate_blank_attribute_key(raw: dict) -> None:
    _find(raw["attributes"], "attr-supplier-name")["key"] = " "


def _mutate_blank_relationship_label(raw: dict) -> None:
    _find(raw["edges"], "rel-invoice-po")["label"] = "  "


BROKEN = [
    (_mutate_unknown_component_pattern, "unknown_pattern", "sys-erp"),
    (_mutate_decision_without_condition, "missing_arg", "e-dec-approve-po"),
    (_mutate_bad_level, "bad_arg", "cap-p2p"),
    (_mutate_unknown_arg, "unknown_arg", "act-po"),
    (_mutate_dangling_endpoint, "dangling_endpoint", "e-sys-po"),
    (_mutate_edge_kind, "edge_kind_mismatch", "e-in-pay-invoice"),
    (_mutate_part_of_cycle, "part_of_cycle", "cap-b"),
    (_mutate_duplicate_key, "duplicate_key", "act-pay"),
    (_mutate_duplicate_id, "duplicate_id", "e-sys-po"),
    (_mutate_missing_label, "missing_label", "role-ap"),
    (_mutate_attribute_owner, "attribute_owner", "attr-supplier-name"),
    (_mutate_bad_datatype, "bad_datatype", "attr-supplier-name"),
    (_mutate_bad_cardinality, "bad_cardinality", "attr-supplier-id"),
    (_mutate_relationship_without_label, "missing_arg", "rel-invoice-po"),
    (_mutate_axiom_dangling_ref, "axiom_dangling_ref", "ax-invoice-refers-po"),
    (_mutate_axiom_bad_arg, "bad_arg", "ax-invoice-refers-po"),
    (_mutate_axiom_unknown_pattern, "unknown_pattern", "ax-invoice-refers-po"),
    (_mutate_turtle_placeholder_missing, "axiom_dangling_ref", "ax-po-not-invoice"),
    (_mutate_turtle_unparseable, "axiom_turtle", "ax-po-not-invoice"),
    (_mutate_ottr_axiom_with_turtle, "axiom_form", "ax-invoice-refers-po"),
    (_mutate_missing_dependency, "dependency_missing", "mini-p2p"),
    (_mutate_bad_layer, "pack_header", "mini-p2p"),
    (_mutate_id_unsafe_for_iri, "bad_id", "sys erp"),
    (_mutate_axiom_external_iri_not_absolute, "bad_arg", "ax-invoice-refers-po"),
    (_mutate_empty_required_string, "missing_arg", "e-dec-approve-po"),
    (_mutate_missing_datatype, "bad_datatype", "attr-supplier-name"),
    (_mutate_blank_label, "missing_label", "role-ap"),
    (_mutate_blank_attribute_key, "missing_label", "attr-supplier-name"),
    (_mutate_blank_relationship_label, "missing_arg", "rel-invoice-po"),
]


def test_axiom_may_reference_an_absolute_external_iri() -> None:
    raw = copy.deepcopy(_raw())
    _find(raw["axioms"], "ax-invoice-refers-po")["args"]["filler"] = {
        "iri": "https://w3id.org/hsu-aut/VDI3682#Information"
    }
    assert validate_pack(pack_from_dict(raw)) == []


@pytest.mark.parametrize(
    "mutate",
    [
        lambda raw: raw.__setitem__("components", ["not-an-object"]),
        lambda raw: raw["edges"][0].__setitem__("args", "sequence=1"),
        lambda raw: raw.__setitem__("dependencies", "core"),
        lambda raw: raw["attributes"].append(7),
    ],
    ids=["component-string", "args-string", "dependencies-string", "attribute-int"],
)
def test_pack_file_rejects_wrong_json_types(mutate) -> None:  # noqa: ANN001
    raw = copy.deepcopy(_raw())
    mutate(raw)
    with pytest.raises(PackFileError):
        pack_from_dict(raw)


def test_pack_file_rejects_a_non_integer_version() -> None:
    raw = copy.deepcopy(_raw())
    raw["version"] = "x"
    with pytest.raises(PackFileError):
        pack_from_dict(raw)


@pytest.mark.parametrize(
    ("mutate", "code", "element_id"), BROKEN, ids=[b[1] + ":" + b[2] for b in BROKEN]
)
def test_each_rule_fails_loudly_with_its_element(
    mutate, code: str, element_id: str
) -> None:  # noqa: ANN001
    raw = copy.deepcopy(_raw())
    mutate(raw)
    pack = pack_from_dict(raw)
    issues = validate_pack(pack)
    assert (code, element_id) in {(i.code, i.element_id) for i in issues}, issues
    with pytest.raises(ProjectionError) as caught:
        project(pack)
    assert code in {i.code for i in caught.value.issues}


def test_shacl_gate_fires_and_names_the_element() -> None:
    shapes = Graph().parse(
        data="""
@prefix sh: <http://www.w3.org/ns/shacl#> .
@prefix otsm: <http://ots.local/meta/> .
otsm:EveryActivityHasAPerformer a sh:NodeShape ;
    sh:targetClass otsm:Activity ;
    sh:property [ sh:path otsm:performedBy ; sh:minCount 1 ; sh:message "no performer" ] .
""",
        format="turtle",
    )
    with pytest.raises(ProjectionError) as caught:
        project(read_pack(PACK_FILE), shapes=shapes)
    flagged = {i.element_id for i in caught.value.issues if i.code == "shacl"}
    assert flagged == {"act-approve", "act-receive"}


def test_default_shapes_reject_a_half_restriction_from_opaque_turtle() -> None:
    raw = copy.deepcopy(_raw())
    raw["axioms"].append(
        {
            "id": "ax-half",
            "form": "turtle",
            "status": "opaque",
            "turtle": "@prefix owl: <http://www.w3.org/2002/07/owl#> . "
            "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . "
            "{{ref:ent-gr}} rdfs:subClassOf [ a owl:Restriction ; owl:onProperty {{ref:rel-po-supplier}} ] .",
        }
    )
    pack = pack_from_dict(raw)
    assert validate_pack(pack) == []  # the model validator cannot see inside Turtle
    with pytest.raises(ProjectionError) as caught:
        project(pack)
    assert ("shacl", "ent-gr") in {(i.code, i.element_id) for i in caught.value.issues}


def _split_packs() -> tuple[dict, dict]:
    return split_entities_and_flows(_raw(), "core-entities-test", "p2p-flow-test")


def test_cross_pack_edges_resolve_through_declared_dependencies() -> None:
    entities_raw, flows_raw = _split_packs()
    entities, flows = pack_from_dict(entities_raw), pack_from_dict(flows_raw)
    assert validate_pack(entities) == []
    assert validate_pack(flows, [entities]) == []
    combined = project(entities) + project(flows, [entities])
    golden = Graph().parse(GOLDEN_FILE, format="turtle")
    assert isomorphic(combined, golden)
    codes = {i.code for i in validate_pack(flows)}
    assert {"dependency_missing", "dangling_endpoint"} <= codes


def test_plain_language_uses_labels() -> None:
    pack = read_pack(PACK_FILE)
    labels = {c.id: c.label for c in pack.components} | {
        e.id: e.label for e in pack.edges
    }
    axiom = next(x for x in pack.axioms if x.id == "ax-invoice-refers-po")
    assert render_plain_language(axiom, labels.get) == (
        "Every Supplier invoice has at least one refers to that is a Purchase order."
    )
    turtle_axiom = next(x for x in pack.axioms if x.id == "ax-po-not-invoice")
    assert render_plain_language(turtle_axiom, labels.get) is None


def test_component_iris_derive_from_ids_not_labels() -> None:
    raw = copy.deepcopy(_raw())
    _find(raw["components"], "act-po")["label"] = "Raise PO"
    graph = project(pack_from_dict(raw))
    renamed = URIRef(element_iri("act-po"))
    assert (renamed, RDFS.label, Literal("Raise PO")) in graph
    assert (
        renamed,
        URIRef("http://ots.local/meta/next"),
        URIRef(element_iri("act-receive")),
    ) in graph


def test_cli_validate_and_project(tmp_path: Path) -> None:
    runner = CliRunner()
    ok = runner.invoke(app, ["validate", str(PACK_FILE)])
    assert ok.exit_code == 0, ok.output
    out = tmp_path / "mini.ttl"
    projected = runner.invoke(app, ["project", str(PACK_FILE), "--out", str(out)])
    assert projected.exit_code == 0, projected.output
    assert isomorphic(
        Graph().parse(out, format="turtle"), Graph().parse(GOLDEN_FILE, format="turtle")
    )

    raw = copy.deepcopy(_raw())
    _mutate_dangling_endpoint(raw)
    broken = tmp_path / "broken.json"
    broken.write_text(json.dumps(raw), encoding="utf-8")
    failed = runner.invoke(app, ["validate", str(broken)])
    assert failed.exit_code == 1
    assert "dangling_endpoint [e-sys-po]" in failed.output
