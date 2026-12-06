"""The Steps list refuses a diagram it would flatten.

Plan S11 of docs/superpowers/plans/2026-12-04-workshop-journey-remediation.md
(F2, containment half).

Pure-function tests: nothing here opens a database connection. conftest.py only
puts services/api on sys.path, and db.py's module-level create_engine is lazy,
so these run on a cold machine with Postgres down. Verified by importing the
router with OTS_DATABASE_URL pointed at a dead port.
"""

from __future__ import annotations

from process_model_bpmn import generate_bpmn
from process_model_router import (
    bpmn_has_non_task_flow_nodes,
    bpmn_non_representable_nodes,
)

GATEWAY = '<bpmn:exclusiveGateway id="Gateway_1" name="Approved?" />'


def _linear_xml() -> str:
    return generate_bpmn(
        "o2c",
        [
            {"id": "step-a", "name": "Raise order", "function_unit": "sales"},
            {"id": "step-b", "name": "Ship order", "function_unit": "logistics"},
        ],
    )


def _with_gateway() -> str:
    xml = _linear_xml()
    marker = "</bpmn:process>"
    assert marker in xml, "the generator no longer closes bpmn:process"
    return xml.replace(marker, GATEWAY + marker)


def test_a_linear_diagram_is_editable() -> None:
    xml = _linear_xml()
    # The generated diagram also carries laneSet and sequenceFlow children. A
    # guard that counts every child of bpmn:process instead of every flow node
    # reports True here and blocks editing on every diagram in the product.
    assert "laneSet" in xml and "sequenceFlow" in xml
    assert bpmn_non_representable_nodes(xml) == []
    assert bpmn_has_non_task_flow_nodes(xml) is False


def test_a_gateway_blocks_step_editing() -> None:
    xml = _with_gateway()
    assert bpmn_non_representable_nodes(xml) == ["exclusiveGateway"]
    assert bpmn_has_non_task_flow_nodes(xml) is True


def test_the_guard_can_fail() -> None:
    """A guard hard-wired to one answer fails here, whichever answer it is."""
    assert bpmn_has_non_task_flow_nodes(_linear_xml()) != bpmn_has_non_task_flow_nodes(
        _with_gateway()
    )


def test_an_unreadable_diagram_blocks_rather_than_opens() -> None:
    """Fails CLOSED. Being wrong the other way flattens captured work."""
    for broken in ("<bpmn:definitions>", "not xml at all", "<other/>"):
        assert bpmn_has_non_task_flow_nodes(broken) is True, broken


def test_no_stored_diagram_is_not_a_block() -> None:
    """Nothing to flatten is not the same as a diagram that cannot be held."""
    for empty in ("", "   "):
        assert bpmn_non_representable_nodes(empty) == []


def test_an_unknown_element_blocks_too() -> None:
    """The allowlist is of what the Steps list CAN hold, not of what it cannot."""
    xml = _linear_xml().replace(
        "</bpmn:process>", '<bpmn:subProcess id="Sub_1" /></bpmn:process>'
    )
    assert bpmn_non_representable_nodes(xml) == ["subProcess"]
