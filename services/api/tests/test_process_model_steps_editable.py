"""The guard is WIRED, not just correct.

Plan S11. test_bpmn_step_guard.py proves the pure function; this proves the
process-model GET actually carries its answer, which is the half a hard-wired
`steps_editable=True` would pass. Needs Postgres (0.6 of the plan).
"""

from __future__ import annotations

HEADERS = {"X-OTS-Role": "consultant"}
GATEWAY = '<bpmn:exclusiveGateway id="Gateway_1" name="Approved?" />'


def _client():
    from fastapi.testclient import TestClient

    from main import app

    return TestClient(app)


def _engagement(client) -> str:
    created = client.post(
        "/api/v1/engagements",
        json={"name": "S11", "client": "Zeta", "industry": "generic"},
        headers=HEADERS,
    )
    assert created.status_code == 200, created.text
    return created.json()["id"]


def _model(client, eng_id: str) -> dict:
    got = client.get(f"/api/v1/process-model/{eng_id}/o2c", headers=HEADERS)
    assert got.status_code == 200, got.text
    return got.json()


def test_a_stream_with_no_stored_diagram_is_editable() -> None:
    client = _client()
    eng_id = _engagement(client)
    body = _model(client, eng_id)
    assert body["stepsEditable"] is True
    assert body["stepsBlockedReason"] is None


def test_a_stored_gateway_makes_the_steps_list_read_only() -> None:
    client = _client()
    eng_id = _engagement(client)

    # Seed a real diagram, then store a branching version of it.
    seeded = client.post(
        f"/api/v1/process-model/{eng_id}/o2c/seed-from-baseline",
        headers=HEADERS,
    )
    assert seeded.status_code in (200, 201), seeded.text
    assert _model(client, eng_id)["stepsEditable"] is True, (
        "a seeded straight-line diagram must stay editable, or the guard "
        "blocks every process in the product"
    )

    state = client.get(f"/api/v1/process/{eng_id}/o2c", headers=HEADERS)
    assert state.status_code == 200, state.text
    xml = state.json()["bpmnXml"]
    assert "</bpmn:process>" in xml
    saved = client.put(
        f"/api/v1/process/{eng_id}/o2c",
        json={"bpmnXml": xml.replace("</bpmn:process>", GATEWAY + "</bpmn:process>")},
        headers=HEADERS,
    )
    assert saved.status_code == 200, saved.text

    body = _model(client, eng_id)
    assert body["stepsEditable"] is False
    assert "exclusiveGateway" in body["stepsBlockedReason"]
    assert "BPMN tab" in body["stepsBlockedReason"]
