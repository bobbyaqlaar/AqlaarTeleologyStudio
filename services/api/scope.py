"""Function-unit scoped edit checks for consultant + stakeholder co-edit.

Consultants may edit everything. Stakeholders may edit artefacts whose
function unit is in their assigned scope. Untagged elements are
consultant-only. Stream-level teleology rows (function_unit is None) are
editable by any stakeholder.
"""

from __future__ import annotations

from fastapi import Depends, HTTPException

from audit import Actor, get_actor


def can_edit_all(actor: Actor) -> bool:
    return actor.role == "consultant"


def can_edit_unit(actor: Actor, function_unit: str | None) -> bool:
    if can_edit_all(actor):
        return True
    if actor.role != "stakeholder":
        return False
    if function_unit is None:
        # Stream-level teleology / unscoped rows: any stakeholder
        return True
    return function_unit in actor.function_units


def can_edit_element(actor: Actor, function_unit: str | None) -> bool:
    """BPMN/OWL elements: untagged → consultant only."""
    if can_edit_all(actor):
        return True
    if function_unit is None or function_unit == "":
        return False
    return can_edit_unit(actor, function_unit)


def require_consultant(actor: Actor, detail: str = "Consultant role required") -> None:
    if not can_edit_all(actor):
        raise HTTPException(status_code=403, detail=detail)


def require_reviewer(
    actor: Actor,
    detail: str = "Consultant or stakeholder role required",
) -> None:
    """Stream approval / review queue: both roles may approve or reject."""
    if actor.role not in ("consultant", "stakeholder"):
        raise HTTPException(status_code=403, detail=detail)


def require_edit_unit(
    actor: Actor,
    function_unit: str | None,
    *,
    detail: str = "Outside function-unit scope",
) -> None:
    if not can_edit_unit(actor, function_unit):
        raise HTTPException(status_code=403, detail=detail)


def require_edit_element(
    actor: Actor,
    function_unit: str | None,
    *,
    detail: str = "Outside function-unit scope",
) -> None:
    if not can_edit_element(actor, function_unit):
        raise HTTPException(status_code=403, detail=detail)


def _consultant_actor(actor: Actor = Depends(get_actor)) -> Actor:
    require_consultant(actor)
    return actor


ConsultantDep = Depends(_consultant_actor)
