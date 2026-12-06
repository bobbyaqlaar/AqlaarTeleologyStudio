"""Contract pin: an initiative can be returned to draft from either end state.

Plan S10 of docs/superpowers/plans/2026-12-04-workshop-journey-remediation.md.

This test is GREEN the first time it runs, and that is the point: F6 was a UI
defect only. `set_initiative_status` validates against `OPTION_STATUSES`
(solutions_router.py:237), which has always held "draft", so the API accepted
the return before this slice and the frontend was strictly more restrictive
than the contract. Pinning it here means a later narrowing of that set breaks a
test instead of silently re-closing the door the UI now offers.
"""

from __future__ import annotations

import pytest

from llm import LlmUnavailable

HEADERS = {"X-OTS-Role": "consultant"}
STATUS_PATH = "/api/v1/solutions/{eng}/initiatives/{iid}/status"


def _client():
    from fastapi.testclient import TestClient

    from main import app

    return TestClient(app)


def _engagement_with_initiatives(client) -> tuple[str, str]:
    """A two-stream engagement with at least one drafted initiative."""
    created = client.post(
        "/api/v1/engagements",
        json={"name": "S10", "client": "Zeta", "industry": "generic"},
        headers=HEADERS,
    )
    assert created.status_code == 200, created.text
    eng = created.json()
    eng_id = eng["id"]
    cfg = client.patch(
        f"/api/v1/engagements/{eng_id}/config",
        json={
            "industry": "generic",
            "enterpriseFunctions": eng["enterpriseFunctions"],
            "valueStreams": [
                {
                    "type": "o2c",
                    "label": "Order to Cash",
                    "enabled": True,
                    "origin": "native",
                },
                {
                    "type": "p2p",
                    "label": "Procure to Pay",
                    "enabled": True,
                    "origin": "native",
                },
            ],
            "autoLoadTemplates": True,
        },
        headers=HEADERS,
    )
    assert cfg.status_code == 200, cfg.text

    drafted = client.post(
        f"/api/v1/agents/{eng_id}/draft-initiatives",
        headers=HEADERS,
    )
    assert drafted.status_code == 200, drafted.text
    items = drafted.json()["initiatives"]
    assert items, "no initiative was drafted, so there is nothing to dismiss"
    return eng_id, items[0]["id"]


def _set(client, eng_id: str, iid: str, status: str):
    return client.post(
        STATUS_PATH.format(eng=eng_id, iid=iid),
        json={"status": status},
        headers=HEADERS,
    )


def test_initiative_status_returns_a_dismissed_row_to_draft(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def _down(*_args, **_kwargs):
        raise LlmUnavailable("down")

    monkeypatch.setattr("agents_router.generate_json", _down)
    client = _client()
    eng_id, iid = _engagement_with_initiatives(client)

    dismissed = _set(client, eng_id, iid, "dismissed")
    assert dismissed.status_code == 200, dismissed.text
    assert dismissed.json()["status"] == "dismissed"

    restored = _set(client, eng_id, iid, "draft")
    assert restored.status_code == 200, restored.text
    assert restored.json()["status"] == "draft"

    # The response body is not the record. Read it back.
    listed = client.get(
        f"/api/v1/solutions/{eng_id}/initiatives",
        headers=HEADERS,
    )
    assert listed.status_code == 200, listed.text
    row = next(item for item in listed.json() if item["id"] == iid)
    assert row["status"] == "draft"


def test_initiative_status_returns_an_accepted_row_to_draft(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def _down(*_args, **_kwargs):
        raise LlmUnavailable("down")

    monkeypatch.setattr("agents_router.generate_json", _down)
    client = _client()
    eng_id, iid = _engagement_with_initiatives(client)

    accepted = _set(client, eng_id, iid, "accepted")
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["status"] == "accepted"

    restored = _set(client, eng_id, iid, "draft")
    assert restored.status_code == 200, restored.text
    assert restored.json()["status"] == "draft"


def test_initiative_status_still_refuses_a_status_off_the_list(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The widened UI must not be read as a widened contract."""

    async def _down(*_args, **_kwargs):
        raise LlmUnavailable("down")

    monkeypatch.setattr("agents_router.generate_json", _down)
    client = _client()
    eng_id, iid = _engagement_with_initiatives(client)

    for bogus in ("restored", "DRAFT", ""):
        rejected = _set(client, eng_id, iid, bogus)
        assert rejected.status_code == 400, f"{bogus!r}: {rejected.text}"
