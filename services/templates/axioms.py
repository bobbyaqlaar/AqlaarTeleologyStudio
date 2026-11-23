"""Axiom escape hatch helpers: references, placeholders, plain language.

One function computes an axiom's references (`axiom_refs`) — the store derives
template_axiom_refs from it and the validator resolves exactly the same set.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping

from services.templates import catalog
from services.templates.model import Axiom, element_iri

PLACEHOLDER = re.compile(r"\{\{ref:([^{}\s]+)\}\}")


def axiom_refs(axiom: Axiom) -> set[str]:
    """Every element id an axiom mentions (args refs, placeholders, anchor)."""
    refs: set[str] = set()
    if axiom.anchor_id:
        refs.add(axiom.anchor_id)
    if axiom.form == "ottr":
        for value in axiom.args.values():
            if isinstance(value, Mapping) and isinstance(value.get("ref"), str):
                refs.add(value["ref"])
    elif axiom.form == "turtle" and axiom.turtle:
        refs.update(PLACEHOLDER.findall(axiom.turtle))
    return refs


def substitute_placeholders(turtle: str) -> str:
    """Replace {{ref:<id>}} with the element's IRI in angle brackets."""
    return PLACEHOLDER.sub(lambda m: f"<{element_iri(m.group(1))}>", turtle)


def arg_iri(value: object) -> str | None:
    """IRI an ottr-form axiom argument stands for, or None if malformed."""
    if not isinstance(value, Mapping):
        return None
    if isinstance(value.get("ref"), str) and value["ref"]:
        return element_iri(value["ref"])
    if isinstance(value.get("iri"), str) and value["iri"]:
        return value["iri"]
    return None


def render_plain_language(
    axiom: Axiom, label_of: Callable[[str], str | None]
) -> str | None:
    """Consultant-facing sentence for an ottr-form axiom; None for Turtle."""
    if axiom.form != "ottr" or not axiom.pattern:
        return None
    name = catalog.pattern_name(axiom.pattern)
    phrase = catalog.AXIOM_PHRASES.get(name or "")
    if phrase is None:
        return None
    words: dict[str, str] = {}
    for param, value in axiom.args.items():
        if isinstance(value, Mapping) and isinstance(value.get("ref"), str):
            words[param] = label_of(value["ref"]) or value["ref"]
        elif isinstance(value, Mapping) and isinstance(value.get("iri"), str):
            words[param] = value["iri"].rsplit("/", 1)[-1].rsplit("#", 1)[-1]
    try:
        return phrase.format(**words)
    except KeyError:
        return None
