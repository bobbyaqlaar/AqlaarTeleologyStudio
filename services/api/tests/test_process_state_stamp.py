"""Every process-state reply carries the write stamp a save can quote back.

PB-123. Plan S15 made `updatedAt` a save precondition, but `ProcessStateModel`
had a second, private builder in `agents_router.py` that set no stamp, so
`apply-bpmn-edit` answered `updatedAt: null` — measured 2026-12-20 — and a save
quoting that reply skipped the precondition and was last-write-wins.

The contract test needs Postgres: `docker compose up -d postgres fuseki`.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

API = Path(__file__).resolve().parents[1]
HEADERS = {"X-OTS-Role": "consultant"}
STREAM = "o2c"


# Pydantic's other ways to build a model without going through from_row.
_BYPASSES = {"model_validate", "model_validate_json", "model_construct"}


def _builds_the_model(node: ast.AST) -> bool:
    if not isinstance(node, ast.Call):
        return False
    func = node.func
    if isinstance(func, ast.Name):
        return func.id == "ProcessStateModel"
    return (
        isinstance(func, ast.Attribute)
        and func.attr in _BYPASSES
        and isinstance(func.value, ast.Name)
        and func.value.id == "ProcessStateModel"
    )


def _sweep() -> tuple[list[str], list[str], dict[str, list[str]]]:
    """Every non-test module parsed; every call that builds a ProcessStateModel
    outside the class, as `module:line`; and the methods of every class named
    ProcessStateModel, by module."""
    parsed, calls, classes = [], [], {}
    for path in sorted(API.glob("*.py")):
        tree = ast.parse(path.read_text(), filename=str(path))
        parsed.append(path.name)
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef) and node.name == "ProcessStateModel":
                classes[path.name] = [
                    item.name for item in node.body if isinstance(item, ast.FunctionDef)
                ]
            if _builds_the_model(node):
                calls.append(f"{path.name}:{node.lineno}")
    return parsed, calls, classes


def test_the_model_has_one_builder() -> None:
    parsed, calls, classes = _sweep()
    assert {"process_router.py", "agents_router.py"} <= set(parsed), parsed
    assert classes == {"process_router.py": ["from_row"]}, classes
    # Everything else goes through from_row; any other construction is a
    # second builder, which is how the stamp went missing.
    assert calls == [], calls


def test_the_stamp_is_required() -> None:
    from process_router import ProcessStateModel

    assert ProcessStateModel.model_fields["updated_at"].is_required()


@pytest.fixture(scope="module")
def client():
    from fastapi.testclient import TestClient

    from main import app

    return TestClient(app)


def test_an_applied_ai_edit_returns_a_stamp_the_next_save_can_quote(client) -> None:
    import bpmn_edit

    created = client.post(
        "/api/v1/engagements",
        json={"name": "PB-123 stamp", "client": "Zeta", "industry": "generic"},
        headers=HEADERS,
    )
    assert created.status_code == 200, created.text
    path = f"/api/v1/process/{created.json()['id']}/{STREAM}"
    before = client.get(path, headers=HEADERS).json()
    first = bpmn_edit.tasks_ordered(before["bpmnXml"])[0]["id"]

    edited = client.post(
        f"/api/v1/agents/{created.json()['id']}/{STREAM}/apply-bpmn-edit",
        json={"op": "rename", "taskId": first, "name": "PB-123", "rationale": "t"},
        headers=HEADERS,
    )
    assert edited.status_code == 200, edited.text
    stamp = edited.json()["updatedAt"]
    assert stamp, "apply-bpmn-edit returned no write stamp"
    assert stamp != before["updatedAt"], "the edit did not move the stamp"
    assert stamp == client.get(path, headers=HEADERS).json()["updatedAt"]

    # The stamp is a real precondition on the edit path: the pre-edit one is
    # refused, the edit's own is accepted.
    stale = client.put(
        path,
        json={"bpmnXml": before["bpmnXml"], "expectedUpdatedAt": before["updatedAt"]},
        headers=HEADERS,
    )
    assert stale.status_code == 409, stale.text
    fresh = client.put(
        path,
        json={"bpmnXml": edited.json()["bpmnXml"], "expectedUpdatedAt": stamp},
        headers=HEADERS,
    )
    assert fresh.status_code == 200, fresh.text
