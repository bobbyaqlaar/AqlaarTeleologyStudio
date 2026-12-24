"""PB-129 — the one test that talks to a real ollama daemon.

The e2e suite used to be the only run that took `generate_json` to a live
model. It answers from a stub now, so this module holds that ground: the real
app, the real prompt, the real daemon, and the route's own filter on the reply.
`draft-process-tags` is the route because it drops any step id it did not list,
so a passing test means the model's reply was read and matched, not only
received.

Opt-in, because a machine without the daemon cannot run it, CI included:

    OTS_LIVE_OLLAMA=1 … python -m pytest services/api/tests/test_llm_live_ollama.py

Not opted in, it is skipped, and conftest.py prints `LIVE OLLAMA TEST: NOT RUN`
under the results so that a green run cannot be read as proof of this path.
Opted in, nothing here skips: a stopped daemon or an unpulled model fails.
"""

from __future__ import annotations

import os
from collections.abc import Iterator

import pytest

import llm

HEADERS = {"X-OTS-Role": "consultant"}
STREAM = "custom-live-check"
STEPS = {
    "Task_1": "Capture the customer's order",
    "Task_2": "Check the customer's credit limit",
    "Task_3": "Send the invoice",
}

pytestmark = pytest.mark.skipif(
    os.getenv("OTS_LIVE_OLLAMA") != "1",
    reason="set OTS_LIVE_OLLAMA=1 to call the real ollama daemon",
)


@pytest.fixture
def client():
    from fastapi.testclient import TestClient

    from main import app

    return TestClient(app)


@pytest.fixture
def engagement(client) -> Iterator[str]:
    """One small custom stream: three steps, none of them tagged."""
    from linear_bpmn import render_linear_bpmn_xml

    created = client.post(
        "/api/v1/engagements",
        json={"name": "PB-129 live", "client": "Zeta", "industry": "generic"},
        headers=HEADERS,
    )
    assert created.status_code == 200, created.text
    eng = created.json()
    path = f"/api/v1/process/{eng['id']}/{STREAM}"
    try:
        configured = client.patch(
            f"/api/v1/engagements/{eng['id']}/config",
            json={
                "industry": "generic",
                "enterpriseFunctions": eng["enterpriseFunctions"],
                "valueStreams": [
                    {
                        "type": STREAM,
                        "label": "Live Check",
                        "enabled": True,
                        "origin": "custom",
                        "sourceIndustry": None,
                    }
                ],
                "autoLoadTemplates": True,
            },
            headers=HEADERS,
        )
        assert configured.status_code == 200, configured.text
        opened = client.get(path, headers=HEADERS)
        assert opened.status_code == 200, opened.text
        saved = client.put(
            path,
            json={
                "bpmnXml": render_linear_bpmn_xml(
                    STREAM,
                    [(task_id, name, "operations") for task_id, name in STEPS.items()],
                    process_name="Live Check",
                ),
                "expectedUpdatedAt": opened.json()["updatedAt"],
            },
            headers=HEADERS,
        )
        assert saved.status_code == 200, saved.text
        yield eng["id"]
    finally:
        client.delete(f"/api/v1/engagements/{eng['id']}", headers=HEADERS)


def test_a_drafting_route_is_answered_by_the_real_daemon(
    client, engagement: str
) -> None:
    assert llm.provider() == "ollama", "conftest.py no longer selects the daemon"

    drafted = client.post(
        f"/api/v1/agents/{engagement}/{STREAM}/draft-process-tags", headers=HEADERS
    )

    # A daemon that is down is a 502 whose detail names the model and its URL.
    assert drafted.status_code == 200, drafted.text
    body = drafted.json()
    assert body["source"] == "ollama"
    # The route drops a step id the model made up; what is left is real.
    assert body["suggestions"], "the model answered, but matched no step id"
    assert {s["taskId"]: s["taskName"] for s in body["suggestions"]}.items() <= (
        STEPS.items()
    )
