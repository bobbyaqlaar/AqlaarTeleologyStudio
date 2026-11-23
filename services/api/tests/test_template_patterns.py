"""The pattern catalog (services/templates/patterns/ots.stottr) and the rules
keyed by it stay in step — parsed from the .stottr file, not hand-listed."""

from __future__ import annotations

import re

from services.templates import catalog

HEAD = re.compile(r"^t:(\w+) \[(.*?)\] :: \{(.*?)^\} \.", re.MULTILINE | re.DOTALL)
OPTIONAL_PARAM = re.compile(r"\?\s+(?:ottr:IRI|xsd:\w+)\s+\?(\w+)")
NESTED_CALL = re.compile(r"\bt:\w+\(([^)]*)\)")


def _templates(text: str) -> dict[str, tuple[str, str]]:
    return {m.group(1): (m.group(2), m.group(3)) for m in HEAD.finditer(text)}


def _authoring_violations(text: str) -> list[str]:
    """Rules maplib 0.20.x forces on ots.stottr (see its header)."""
    problems: list[str] = []
    # Comment lines may *document* the rule; only pattern text is checked.
    text = "\n".join(
        line for line in text.splitlines() if not line.lstrip().startswith("#")
    )
    if "ottr:none" in text:
        problems.append("uses ottr:none")
    for name, (head, body) in _templates(text).items():
        optional = set(OPTIONAL_PARAM.findall(head))
        for call in NESTED_CALL.findall(body):
            passed = {v for v in re.findall(r"\?(\w+)", call)}
            leaked = sorted(optional & passed)
            if leaked:
                problems.append(
                    f"{name} passes optional {leaked} into a nested template"
                )
    return problems


def test_every_catalog_pattern_has_exactly_one_rule_home() -> None:
    names = set(_templates(catalog.stottr_text()))
    ruled = (
        set(catalog.NODE_KINDS)
        | set(catalog.EDGE_RULES)
        | set(catalog.AXIOM_PHRASES)
        | {catalog.ATTRIBUTE_PATTERN}
        | set(catalog.INTERNAL_PATTERNS)
    )
    assert names, "no templates parsed from ots.stottr"
    assert names == ruled, (
        f"unruled: {sorted(names - ruled)}; stale rules: {sorted(ruled - names)}"
    )
    homes = [
        set(catalog.NODE_KINDS),
        set(catalog.EDGE_RULES),
        set(catalog.AXIOM_PHRASES),
        {catalog.ATTRIBUTE_PATTERN},
        set(catalog.INTERNAL_PATTERNS),
    ]
    for i, a in enumerate(homes):
        for b in homes[i + 1 :]:
            assert not (a & b), f"pattern in two rule homes: {sorted(a & b)}"


def test_maplib_signatures_cover_the_file() -> None:
    assert set(catalog.signatures()) == set(_templates(catalog.stottr_text()))


def test_first_parameter_names_the_element() -> None:
    sigs = catalog.signatures()
    for name in catalog.NODE_KINDS:
        assert sigs[name].params[0].name == "iri", name
    assert sigs[catalog.ATTRIBUTE_PATTERN].params[0].name == "iri"
    for name in catalog.EDGE_RULES:
        assert [p.name for p in sigs[name].params[:3]] == ["edge", "from", "to"], name
    for name in catalog.AXIOM_PHRASES:
        assert sigs[name].params[0].name == "axiom", name


def test_axiom_phrases_name_only_real_parameters() -> None:
    sigs = catalog.signatures()
    for name, phrase in catalog.AXIOM_PHRASES.items():
        placeholders = set(re.findall(r"\{(\w+)\}", phrase))
        params = {p.name for p in sigs[name].params if p.name != "axiom"}
        assert placeholders == params, (
            f"{name}: phrase {placeholders} vs params {params}"
        )


def test_catalog_obeys_maplib_authoring_rules() -> None:
    assert _authoring_violations(catalog.stottr_text()) == []


def test_authoring_rule_check_can_fail() -> None:
    bad = """
t:Leaky [ ottr:IRI ?iri, ? xsd:string ?label ] :: {
  t:Labelled(?iri, ?label)
} .
t:NoneUser [ ottr:IRI ?iri ] :: {
  t:Other(?iri, ottr:none)
} .
"""
    problems = _authoring_violations(bad)
    assert "uses ottr:none" in problems
    assert any("Leaky passes optional ['label']" in p for p in problems)
