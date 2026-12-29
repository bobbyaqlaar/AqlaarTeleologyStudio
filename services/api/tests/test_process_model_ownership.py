"""A step, variable, method or actor is reached only from its own engagement (PB-166).

The membership gate checks the engagement in the address. These calls name a
second id, which used to be taken from any engagement. Two consultants, each on
an engagement of their own: what one sends about the other's row must answer as
if that row did not exist, and must change nothing.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass

import httpx
import pytest
from fastapi.testclient import TestClient

MODEL = "/api/v1/process-model"
STREAM = "o2c"
UNKNOWN = "none-00000000"


@dataclass(frozen=True)
class Side:
    """One consultant and the engagement only they are on."""

    client: TestClient
    headers: dict[str, str]
    engagement: str
    actor: str
    method: str
    step: str
    variable: str

    def send(self, verb: str, path: str, body: dict | None = None) -> httpx.Response:
        return self.client.request(verb, MODEL + path, json=body, headers=self.headers)

    def process(self, stream: str = STREAM) -> dict:
        answer = self.send("GET", f"/{self.engagement}/{stream}")
        assert answer.status_code == 200, answer.text
        return answer.json()


def _side(client: TestClient, user: str) -> Side:
    headers = {"X-OTS-User-Id": user, "X-OTS-User-Role": "consultant"}

    def post(path: str, body: dict) -> dict:
        answer = client.post(path, json=body, headers=headers)
        assert answer.status_code == 200, answer.text
        return answer.json()

    engagement = post(
        "/api/v1/engagements", {"name": user, "client": "x", "industry": "generic"}
    )["id"]
    own = {"engagementId": engagement}
    actor = post(
        f"{MODEL}/actors", {"name": f"{user} desk", "functionUnit": "finance", **own}
    )["id"]
    method = post(
        f"{MODEL}/methods", {"name": f"{user} secret", "actorId": actor, **own}
    )["id"]
    process = f"{MODEL}/{engagement}/{STREAM}"
    step = post(f"{process}/steps", {"methodId": method, "label": "As it was"})
    variable = post(
        f"{process}/globals", {"name": "order", "conceptUri": "urn:ots:test:Order"}
    )
    return Side(
        client=client,
        headers=headers,
        engagement=engagement,
        actor=actor,
        method=method,
        step=step["steps"][0]["id"],
        variable=variable["globals"][0]["id"],
    )


@pytest.fixture(scope="module")
def client() -> Iterator[TestClient]:
    from main import app

    yield TestClient(app, raise_server_exceptions=False)


@pytest.fixture
def mine(client: TestClient) -> Side:
    return _side(client, "user-own-a")


@pytest.fixture
def theirs(client: TestClient) -> Side:
    return _side(client, "user-own-b")


def test_a_step_is_changed_only_from_its_own_process(mine: Side, theirs: Side) -> None:
    before = theirs.process()
    base = f"/{mine.engagement}/{STREAM}/steps"
    body = {"label": "Changed"}
    refused = mine.send("PATCH", f"{base}/{theirs.step}", body)
    unknown = mine.send("PATCH", f"{base}/{UNKNOWN}", body)
    assert (refused.status_code, refused.json()) == (404, unknown.json())
    assert theirs.process() == before

    other_process = f"/{mine.engagement}/p2p/steps/{mine.step}"
    assert mine.send("PATCH", other_process, body).status_code == 404
    assert mine.process()["steps"][0]["label"] == "As it was"
    own = mine.send("PATCH", f"{base}/{mine.step}", body)
    assert own.status_code == 200, own.text
    assert own.json()["steps"][0]["label"] == "Changed"


@pytest.mark.parametrize(("kind", "row"), [("steps", "step"), ("globals", "variable")])
def test_a_row_is_deleted_only_from_its_own_process(
    mine: Side, theirs: Side, kind: str, row: str
) -> None:
    before = theirs.process()
    base = f"/{mine.engagement}/{STREAM}/{kind}"
    foreign = mine.send("DELETE", f"{base}/{getattr(theirs, row)}")
    unknown = mine.send("DELETE", f"{base}/{UNKNOWN}")
    assert (foreign.status_code, foreign.json()) == (200, unknown.json())
    assert theirs.process() == before

    own_id = getattr(mine, row)
    mine.send("DELETE", f"/{mine.engagement}/p2p/{kind}/{own_id}")
    assert [r["id"] for r in mine.process()[kind]] == [own_id]
    assert mine.send("DELETE", f"{base}/{own_id}").json()[kind] == []


def test_a_step_cannot_use_another_engagements_method(mine: Side, theirs: Side) -> None:
    path = f"/{mine.engagement}/{STREAM}/steps"
    refused = mine.send("POST", path, {"methodId": theirs.method})
    unknown = mine.send("POST", path, {"methodId": UNKNOWN})
    assert (refused.status_code, refused.json()) == (404, unknown.json())
    assert len(mine.process()["steps"]) == 1


def test_a_method_cannot_use_another_engagements_actor(
    mine: Side, theirs: Side
) -> None:
    def create(actor: str, engagement: str | None) -> httpx.Response:
        body = {"name": "New", "actorId": actor, "engagementId": engagement}
        return mine.send("POST", "/methods", body)

    refused = create(theirs.actor, mine.engagement)
    unknown = create(UNKNOWN, mine.engagement)
    assert (refused.status_code, refused.json()) == (404, unknown.json())
    # Everybody sees a shared method, so it cannot name one engagement's actor.
    assert create(mine.actor, None).status_code == 404


def test_a_shared_actor_and_method_work_in_every_engagement(
    mine: Side, theirs: Side
) -> None:
    actor = mine.send("POST", "/actors", {"name": "Shared", "functionUnit": "finance"})
    shared = {"name": "Shared", "actorId": actor.json()["id"]}
    method = mine.send("POST", "/methods", shared)
    assert method.status_code == 200, method.text
    own = mine.send("POST", "/methods", {**shared, "engagementId": mine.engagement})
    assert own.status_code == 200, own.text
    for side in (mine, theirs):
        added = side.send(
            "POST",
            f"/{side.engagement}/{STREAM}/steps",
            {"methodId": method.json()["id"]},
        )
        assert added.status_code == 200, added.text
