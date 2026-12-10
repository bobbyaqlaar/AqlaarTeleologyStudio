"""A stale BPMN save is refused, and an absent precondition still saves.

Plan S15 of docs/superpowers/plans/2026-12-04-workshop-journey-remediation.md
(F9). `save_xml` set `row.bpmn_xml` and `row.updated_at` with no version, etag
or precondition of any kind, so two consultants on one stream were
last-write-wins — reachable through the product, and
`apps/web/e2e/consultant-parallel-discovery.spec.ts` walks exactly that pair.

The field is **optional on purpose** (`two-owners-two-cadences`): the web app
and the API ship independently, so a client that predates it keeps working.
`test_no_precondition_still_saves` is that compatibility window, and it is a
test rather than a sentence so the window cannot be closed by accident.

Needs Postgres (plan § 0.6): `docker compose up -d postgres fuseki`.
"""

from __future__ import annotations

import pytest

HEADERS = {"X-OTS-Role": "consultant"}
STATE_PATH = "/api/v1/process/{eng}/{stream}"
STREAM = "o2c"


def _client():
    from fastapi.testclient import TestClient

    from main import app

    return TestClient(app)


def _engagement(client) -> str:
    created = client.post(
        "/api/v1/engagements",
        json={"name": "S15 precondition", "client": "Zeta", "industry": "generic"},
        headers=HEADERS,
    )
    assert created.status_code == 200, created.text
    return created.json()["id"]


def _state(client, eng: str) -> dict:
    read = client.get(STATE_PATH.format(eng=eng, stream=STREAM), headers=HEADERS)
    assert read.status_code == 200, read.text
    return read.json()


def _edited(xml: str, marker: str) -> str:
    """The stored diagram with one task renamed, so each write differs."""
    assert "</bpmn:process>" in xml, "the stored BPMN no longer closes bpmn:process"
    return xml.replace(
        "</bpmn:process>",
        f'<bpmn:task id="Task_{marker}" name="{marker}" /></bpmn:process>',
    )


def _audit_rows(eng: str) -> int:
    from sqlmodel import func, select

    from db import get_session
    from db_models import AuditEventRow

    with get_session() as session:
        return session.exec(
            select(func.count())
            .select_from(AuditEventRow)
            .where(AuditEventRow.engagement_id == eng)
            .where(AuditEventRow.action == "process.xml_saved")
        ).one()


@pytest.fixture(scope="module")
def client():
    return _client()


def test_the_state_carries_the_write_stamp(client) -> None:
    """The client cannot quote back a value the API never sends."""
    eng = _engagement(client)
    state = _state(client, eng)
    assert state["updatedAt"], f"no updatedAt in {sorted(state)}"


def test_a_matching_precondition_saves(client) -> None:
    eng = _engagement(client)
    before = _state(client, eng)

    saved = client.put(
        STATE_PATH.format(eng=eng, stream=STREAM),
        json={
            "bpmnXml": _edited(before["bpmnXml"], "Matching"),
            "expectedUpdatedAt": before["updatedAt"],
        },
        headers=HEADERS,
    )
    assert saved.status_code == 200, saved.text
    assert "Task_Matching" in saved.json()["bpmnXml"]
    assert saved.json()["updatedAt"] != before["updatedAt"], (
        "the write did not move the stamp, so the next precondition is a no-op"
    )


def test_a_stale_precondition_is_409(client) -> None:
    eng = _engagement(client)
    opened = _state(client, eng)

    # Someone else saves in between, with no precondition of their own.
    other = client.put(
        STATE_PATH.format(eng=eng, stream=STREAM),
        json={"bpmnXml": _edited(opened["bpmnXml"], "Theirs")},
        headers=HEADERS,
    )
    assert other.status_code == 200, other.text

    refused = client.put(
        STATE_PATH.format(eng=eng, stream=STREAM),
        json={
            "bpmnXml": _edited(opened["bpmnXml"], "Mine"),
            "expectedUpdatedAt": opened["updatedAt"],
        },
        headers=HEADERS,
    )
    assert refused.status_code == 409, refused.text
    assert "changed since you opened it" in refused.json()["detail"]

    # The refusal is not cosmetic: the other consultant's diagram still stands.
    after = _state(client, eng)
    assert "Task_Theirs" in after["bpmnXml"]
    assert "Task_Mine" not in after["bpmnXml"]
    assert after["updatedAt"] == other.json()["updatedAt"]


def test_no_precondition_still_saves(client) -> None:
    """The compatibility window: a client that predates the field is served."""
    eng = _engagement(client)
    before = _state(client, eng)

    saved = client.put(
        STATE_PATH.format(eng=eng, stream=STREAM),
        json={"bpmnXml": _edited(before["bpmnXml"], "NoPrecondition")},
        headers=HEADERS,
    )
    assert saved.status_code == 200, saved.text
    assert "Task_NoPrecondition" in saved.json()["bpmnXml"]

    # And again against a stamp it never read, which is what last-write-wins is.
    again = client.put(
        STATE_PATH.format(eng=eng, stream=STREAM),
        json={"bpmnXml": _edited(before["bpmnXml"], "Overwrite")},
        headers=HEADERS,
    )
    assert again.status_code == 200, again.text
    assert "Task_Overwrite" in again.json()["bpmnXml"]


def test_the_precondition_can_fail(client) -> None:
    """Matching and stale must return DIFFERENT statuses.

    A `save_xml` hard-wired to one answer passes one of the two tests above and
    fails here, whichever answer it is hard-wired to.
    """
    eng = _engagement(client)
    opened = _state(client, eng)

    matching = client.put(
        STATE_PATH.format(eng=eng, stream=STREAM),
        json={
            "bpmnXml": _edited(opened["bpmnXml"], "First"),
            "expectedUpdatedAt": opened["updatedAt"],
        },
        headers=HEADERS,
    )
    stale = client.put(
        STATE_PATH.format(eng=eng, stream=STREAM),
        json={
            "bpmnXml": _edited(opened["bpmnXml"], "Second"),
            "expectedUpdatedAt": opened["updatedAt"],
        },
        headers=HEADERS,
    )

    assert matching.status_code != stale.status_code, (
        f"both reads were {matching.status_code}"
    )
    assert (matching.status_code, stale.status_code) == (200, 409)


def test_a_refused_write_records_no_audit_row(client) -> None:
    """Step 4's other half: a write that did not happen is not audited.

    `record_audit` sat below the assignment with nothing between them, so any
    rejection added after it would have logged a save that never occurred.
    """
    eng = _engagement(client)
    opened = _state(client, eng)

    accepted = client.put(
        STATE_PATH.format(eng=eng, stream=STREAM),
        json={
            "bpmnXml": _edited(opened["bpmnXml"], "Audited"),
            "expectedUpdatedAt": opened["updatedAt"],
        },
        headers=HEADERS,
    )
    assert accepted.status_code == 200, accepted.text
    after_one = _audit_rows(eng)
    assert after_one == 1, f"one accepted save wrote {after_one} audit rows"

    refused = client.put(
        STATE_PATH.format(eng=eng, stream=STREAM),
        json={
            "bpmnXml": _edited(opened["bpmnXml"], "Unaudited"),
            "expectedUpdatedAt": opened["updatedAt"],
        },
        headers=HEADERS,
    )
    assert refused.status_code == 409, refused.text
    assert _audit_rows(eng) == after_one, "the refused write was audited anyway"
