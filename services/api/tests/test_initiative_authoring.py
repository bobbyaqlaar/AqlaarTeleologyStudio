"""PB-110: a consultant writes an initiative by hand and edits a draft.

Everything goes through the routes and is read back with GET. The owner's three
answers of 2026-12-28 are pinned here: a redraft keeps what a person wrote or
edited, only a draft can be edited, and one process is enough by hand.
"""

from __future__ import annotations

import pytest
from test_step6_initiatives import _client, _llm_initiative, _two_stream_engagement

from llm import LlmUnavailable

HEADERS = {"X-OTS-Role": "consultant"}
FULL = {
    "name": "One claims desk",
    "narrative": "The room agreed on this.",
    "horizon": "now",
    "streams": ["o2c"],
    "functionUnits": ["sales"],
    "consolidates": ["Two intakes"],
    "orgImpact": {"cost": "Less rework"},
}
CRM = {"applicationId": "salesforce", "effect": "replaces"}


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch):
    async def _down(*_args, **_kwargs):
        raise LlmUnavailable("down")

    monkeypatch.setattr("agents_router.generate_json", _down)
    return _client()


@pytest.fixture
def eng(client):
    eng_id = _two_stream_engagement(client, HEADERS)
    yield eng_id
    gone = client.delete(f"/api/v1/engagements/{eng_id}", headers=HEADERS)
    assert gone.status_code == 204, gone.text


def _url(eng_id: str, iid: str = "") -> str:
    return f"/api/v1/solutions/{eng_id}/initiatives" + (f"/{iid}" if iid else "")


def _list(client, eng_id: str) -> dict[str, dict]:
    reply = client.get(_url(eng_id), headers=HEADERS)
    assert reply.status_code == 200, reply.text
    return {item["id"]: item for item in reply.json()}


def _create(client, eng_id: str, **fields):
    return client.post(_url(eng_id), json={**FULL, **fields}, headers=HEADERS)


def _created(client, eng_id: str, **fields) -> dict:
    reply = _create(client, eng_id, **fields)
    assert reply.status_code == 200, reply.text
    return reply.json()


def _patch(client, eng_id: str, item: dict, **fields):
    return client.patch(
        _url(eng_id, item["id"]),
        json={"expectedUpdatedAt": item["updatedAt"], **fields},
        headers=HEADERS,
    )


def _status(client, eng_id: str, iid: str, status: str) -> dict:
    reply = client.post(
        _url(eng_id, iid) + "/status", json={"status": status}, headers=HEADERS
    )
    assert reply.status_code == 200, reply.text
    return reply.json()


def _draft(client, eng_id: str) -> dict:
    reply = client.post(f"/api/v1/agents/{eng_id}/draft-initiatives", headers=HEADERS)
    assert reply.status_code == 200, reply.text
    return reply.json()


def _inventory(client, eng_id: str) -> dict[str, str]:
    reply = client.get(f"/api/v1/inventory/{eng_id}", headers=HEADERS)
    assert reply.status_code == 200, reply.text
    return {item["id"]: item["name"] for item in reply.json()["applications"]}


def _application(client, eng_id: str, name: str) -> str:
    reply = client.post(
        f"/api/v1/inventory/{eng_id}/applications", json={"name": name}, headers=HEADERS
    )
    assert reply.status_code == 200, reply.text
    return reply.json()["id"]


def _audit(client, eng_id: str, action: str) -> list[dict]:
    reply = client.get(f"/api/v1/audit/{eng_id}", headers=HEADERS)
    assert reply.status_code == 200, reply.text
    return [event for event in reply.json() if event["action"] == action]


def test_a_hand_written_initiative_is_stored_as_typed(client, eng) -> None:
    created = _created(client, eng, name="  One claims desk ")
    stored = _list(client, eng)[created["id"]]
    assert stored == created
    for key, value in FULL.items():
        assert stored[key] == value, key
    assert stored["status"] == "draft"
    assert stored["source"] == "manual"
    assert stored["editedByPerson"] is True
    # One process is enough by hand (owner, 2026-12-28), and it has its link.
    assert [link["streamType"] for link in stored["streamLinks"]] == ["o2c"]
    events = _audit(client, eng, "initiative.created")
    assert [event["artefactId"] for event in events] == [created["id"]]


@pytest.mark.parametrize(
    "bad",
    [
        {"name": "   "},
        {"streams": []},
        {"streams": ["o2c", "BAD!"]},
        {"streams": ["custom-not-here"]},
        {"functionUnits": ["custom-not-here"]},
        {"horizon": "someday"},
        {"orgImpact": {"fame": "Lots"}},
        {"applications": None},
        {"applications": [{"applicationId": "app-none", "effect": "replaces"}]},
        {"applications": [{"applicationId": "a\x00", "effect": "replaces"}]},
        {"applications": [{"applicationId": "salesforce"}]},
        {"applications": [{"applicationId": "salesforce", "effect": "retires"}]},
        {"applications": [{**CRM, "note": "x" * 501}]},
        {"applications": [{**CRM, "note": "a\x00b"}]},
        # Twice, and not the same: which one is meant?
        {"applications": [CRM, {**CRM, "effect": "changes"}]},
        # One that is fine does not carry the other in.
        {"applications": [CRM, {"applicationId": "app-none", "effect": "changes"}]},
    ],
    ids=lambda bad: next(iter(bad)) + "-" + str(next(iter(bad.values())))[:18],
)
def test_a_bad_field_is_refused_and_nothing_is_stored(client, eng, bad) -> None:
    refused = _create(client, eng, **bad)
    assert refused.status_code == 422, refused.text
    assert _list(client, eng) == {}
    assert _inventory(client, eng) == {}

    kept = _created(client, eng)
    refused = _patch(client, eng, kept, **bad)
    assert refused.status_code == 422, refused.text
    assert _list(client, eng) == {kept["id"]: kept}
    assert _inventory(client, eng) == {}


def test_an_initiative_says_what_it_replaces_and_changes(client, eng) -> None:
    ledger = _application(client, eng, "Ledger")
    created = _created(
        client,
        eng,
        applications=[
            {"applicationId": ledger, "effect": "changes", "note": "  The  year end "},
            CRM,
        ],
    )
    assert created["applications"] == [
        {
            "applicationId": ledger,
            "name": "Ledger",
            "effect": "changes",
            "note": "The year end",
        },
        {**CRM, "name": "Salesforce", "note": ""},
    ]
    assert _list(client, eng)[created["id"]] == created
    # A suggestion that is picked joins the inventory, as on a step.
    assert _inventory(client, eng) == {ledger: "Ledger", "salesforce": "Salesforce"}
    # An older screen does not send the field.
    assert _created(client, eng)["applications"] == []


def test_an_edit_of_the_applications_is_an_edit(client, eng) -> None:
    ledger = _application(client, eng, "Ledger")
    drafted = _draft(client, eng)["initiatives"][0]
    assert drafted["applications"] == []
    named = [{"applicationId": ledger, "effect": "replaces", "note": ""}]
    first = _patch(client, eng, drafted, applications=named).json()
    assert first["editedByPerson"] is True
    assert first["applications"] == [{**named[0], "name": "Ledger"}]
    [event] = _audit(client, eng, "initiative.edited")
    assert event["detail"] == {"fields": ["applications"]}
    # So a new draft keeps it.
    _draft(client, eng)
    assert _list(client, eng)[first["id"]] == first

    # The same again is no change, also without the note that is empty anyway;
    # another field leaves it; an empty list clears it.
    assert _patch(client, eng, first, applications=named).json() == first
    del named[0]["note"]
    assert _patch(client, eng, first, applications=named).json() == first
    second = _patch(client, eng, first, narrative="Corrected.").json()
    assert second["applications"] == first["applications"]
    third = _patch(
        client, eng, second, applications=[{**named[0], "effect": "changes"}]
    ).json()
    assert [item["effect"] for item in third["applications"]] == ["changes"]
    assert _patch(client, eng, third, applications=[]).json()["applications"] == []


def test_an_application_of_another_engagement_is_refused(client, eng) -> None:
    other = _two_stream_engagement(client, HEADERS)
    theirs = _application(client, other, "Theirs")
    named = [{"applicationId": theirs, "effect": "replaces"}]
    assert _create(client, eng, applications=named).status_code == 422
    assert _list(client, eng) == {}
    client.delete(f"/api/v1/engagements/{other}", headers=HEADERS)


def test_a_model_does_not_say_what_is_replaced(
    client, eng, monkeypatch: pytest.MonkeyPatch
) -> None:
    _application(client, eng, "Ledger")

    async def _llm(*_args, **_kwargs):
        item = {**_llm_initiative("AI only"), "applications": [CRM]}
        return {"initiatives": [item]}, "openrouter"

    monkeypatch.setattr("agents_router.generate_json", _llm)
    drafted = {item["name"]: item for item in _draft(client, eng)["initiatives"]}
    assert drafted["AI only"]["applications"] == []
    assert all(item["applications"] == [] for item in _list(client, eng).values())
    assert set(_inventory(client, eng).values()) == {"Ledger"}


def test_a_rename_shows_on_every_initiative_at_once(client, eng) -> None:
    ledger = _application(client, eng, "Ledger")
    named = [{"applicationId": ledger, "effect": "replaces"}]
    ids = [_created(client, eng, applications=named)["id"] for _ in range(3)]
    _status(client, eng, ids[0], "accepted")
    _status(client, eng, ids[1], "dismissed")
    [stored] = client.get(f"/api/v1/inventory/{eng}", headers=HEADERS).json()[
        "applications"
    ]
    renamed = client.patch(
        f"/api/v1/inventory/{eng}/applications/{ledger}",
        json={"name": "Books", "expectedUpdatedAt": stored["updatedAt"]},
        headers=HEADERS,
    )
    assert renamed.status_code == 200, renamed.text
    shown = _list(client, eng)
    assert [shown[i]["applications"][0]["name"] for i in ids] == ["Books"] * 3
    back = _status(client, eng, ids[0], "draft")
    assert back["applications"][0]["name"] == "Books"


def test_a_process_that_is_not_loaded_is_refused(client, eng) -> None:
    from sqlmodel import select

    from db import get_session
    from db_models import ValueStreamRow

    kept = _created(client, eng)
    with get_session() as session:
        row = session.exec(
            select(ValueStreamRow).where(
                ValueStreamRow.engagement_id == eng, ValueStreamRow.type == "o2c"
            )
        ).one()
        row.baseline_loaded = False
        session.add(row)
        session.commit()
    assert _create(client, eng).status_code == 422
    assert _create(client, eng, streams=["custom-claims-intake"]).status_code == 200
    # An edit may keep the process the initiative already names.
    edited = _patch(client, eng, kept, streams=["o2c", "custom-claims-intake"])
    assert edited.status_code == 200, edited.text


def test_a_process_that_is_switched_off_is_refused(client, eng) -> None:
    from sqlalchemy.orm.attributes import flag_modified

    from db import get_session
    from db_models import EngagementRow

    with get_session() as session:
        row = session.get(EngagementRow, eng)
        for item in row.value_streams_config:
            if item["type"] == "o2c":
                item["enabled"] = False
        flag_modified(row, "value_streams_config")
        session.add(row)
        session.commit()
    assert _create(client, eng).status_code == 422


def test_an_edit_changes_what_was_sent_and_keeps_the_rest(client, eng) -> None:
    drafted = _draft(client, eng)["initiatives"][0]
    assert drafted["editedByPerson"] is False
    reply = _patch(client, eng, drafted, narrative="Corrected in the room.")
    assert reply.status_code == 200, reply.text
    stored = _list(client, eng)[drafted["id"]]
    assert stored == reply.json()
    assert stored["updatedAt"] != drafted["updatedAt"]
    assert stored == {
        **drafted,
        "narrative": "Corrected in the room.",
        "editedByPerson": True,
        "updatedAt": stored["updatedAt"],
    }
    [event] = _audit(client, eng, "initiative.edited")
    assert event["detail"] == {"fields": ["narrative"]}


def test_changing_processes_keeps_the_links_that_remain(client, eng) -> None:
    drafted = _draft(client, eng)["initiatives"][0]
    links = {link["streamType"]: link for link in drafted["streamLinks"]}
    assert {"o2c", "custom-claims-intake"} <= set(links)
    one = _patch(client, eng, drafted, streams=["o2c"]).json()
    assert one["streams"] == ["o2c"]
    assert one["streamLinks"] == [links["o2c"]]
    two = _patch(client, eng, one, streams=["o2c", "custom-claims-intake"]).json()
    assert two["streamLinks"][0] == links["o2c"]
    assert two["streamLinks"][1]["role"] == "Included"


def test_an_edit_that_changes_nothing_writes_nothing(client, eng) -> None:
    drafted = _draft(client, eng)["initiatives"][0]
    reply = _patch(client, eng, drafted, name=drafted["name"])
    assert reply.status_code == 200, reply.text
    assert reply.json() == drafted
    assert _list(client, eng)[drafted["id"]] == drafted
    assert _audit(client, eng, "initiative.edited") == []


def test_a_stale_edit_is_refused(client, eng) -> None:
    opened = _created(client, eng)
    newer = _patch(client, eng, opened, name="Saved by someone else").json()
    stale = _patch(client, eng, opened, narrative="Typed on the old version")
    assert stale.status_code == 409, stale.text
    assert "changed since you opened it" in stale.json()["detail"]
    assert _list(client, eng) == {opened["id"]: newer}
    unstamped = client.patch(
        _url(eng, opened["id"]), json={"name": "No stamp"}, headers=HEADERS
    )
    assert unstamped.status_code == 422, unstamped.text


@pytest.mark.parametrize("status", ["accepted", "dismissed"])
def test_only_a_draft_can_be_edited(client, eng, status) -> None:
    decided = _status(client, eng, _created(client, eng)["id"], status)
    refused = _patch(client, eng, decided, name="Changed")
    assert refused.status_code == 409, refused.text
    assert "Return it to draft" in refused.json()["detail"]
    assert _list(client, eng)[decided["id"]] == decided
    back = _status(client, eng, decided["id"], "draft")
    assert _patch(client, eng, back, name="Changed").status_code == 200


def test_a_redraft_keeps_what_a_person_wrote_or_edited(client, eng) -> None:
    first = _draft(client, eng)["initiatives"][0]
    edited = _patch(client, eng, first, name="Renamed in the room").json()
    written = _created(client, eng)

    second = _draft(client, eng)
    [untouched] = second["initiatives"]
    assert second["leftOut"] == 0
    assert _list(client, eng) == {
        edited["id"]: edited,
        written["id"]: written,
        untouched["id"]: untouched,
    }
    # The one nobody touched is replaced, as before.
    [fresh] = _draft(client, eng)["initiatives"]
    assert fresh["id"] != untouched["id"]
    assert set(_list(client, eng)) == {edited["id"], written["id"], fresh["id"]}


def test_a_redraft_leaves_out_a_name_a_person_already_has(
    client, eng, monkeypatch: pytest.MonkeyPatch
) -> None:
    first = _draft(client, eng)["initiatives"][0]
    edited = _patch(client, eng, first, narrative="Corrected.").json()
    again = _draft(client, eng)
    assert again["initiatives"] == []
    assert again["leftOut"] == 1
    assert _list(client, eng) == {edited["id"]: edited}

    async def _llm(*_args, **_kwargs):
        items = [_llm_initiative(edited["name"].upper()), _llm_initiative("New idea")]
        return {"initiatives": items}, "openrouter"

    monkeypatch.setattr("agents_router.generate_json", _llm)
    third = _draft(client, eng)
    assert [item["name"] for item in third["initiatives"]] == ["New idea"]
    assert len(_list(client, eng)) == 2


def test_when_every_candidate_is_left_out_nothing_is_replaced(
    client, eng, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def _llm(*_args, **_kwargs):
        return {"initiatives": [_llm_initiative("AI only")]}, "openrouter"

    monkeypatch.setattr("agents_router.generate_json", _llm)
    first = {item["name"]: item for item in _draft(client, eng)["initiatives"]}
    ai = first.pop("AI only")
    [scored] = first.values()
    assert _patch(client, eng, scored, narrative="Corrected.").status_code == 200

    async def _down(*_args, **_kwargs):
        raise LlmUnavailable("down")

    monkeypatch.setattr("agents_router.generate_json", _down)
    assert _draft(client, eng)["leftOut"] == 1
    assert set(_list(client, eng)) == {ai["id"], scored["id"]}


def test_an_edit_during_a_redraft_is_not_lost(client, eng) -> None:
    """The redraft waits for an edit in progress, then sees it."""
    import threading

    from db import get_session
    from db_models import InitiativeRow

    drafted = _draft(client, eng)["initiatives"][0]
    result: dict = {}
    with get_session() as session:
        row = session.get(InitiativeRow, drafted["id"], with_for_update=True)
        row.name = "Edited meanwhile"
        row.edited_by_person = True
        session.add(row)
        session.flush()
        worker = threading.Thread(target=lambda: result.update(_draft(client, eng)))
        worker.start()
        worker.join(timeout=3)
        assert worker.is_alive(), "the redraft did not wait for the edit"
        session.commit()
    worker.join(timeout=30)
    assert not worker.is_alive()
    names = {item["name"] for item in _list(client, eng).values()}
    assert "Edited meanwhile" in names
    assert result["initiatives"]


def test_an_edit_waits_for_the_row(client, eng) -> None:
    """The other half: an edit reads the row only once nobody is changing it."""
    import threading

    from db import get_session, now_iso
    from db_models import InitiativeRow

    opened = _created(client, eng)
    result: dict = {}
    with get_session() as session:
        row = session.get(InitiativeRow, opened["id"], with_for_update=True)
        row.name = "Saved first"
        row.updated_at = now_iso()
        session.add(row)
        session.flush()

        def _edit() -> None:
            result["code"] = _patch(client, eng, opened, name="Second").status_code

        worker = threading.Thread(target=_edit)
        worker.start()
        worker.join(timeout=2)
        session.commit()
    worker.join(timeout=30)
    assert result == {"code": 409}
    assert _list(client, eng)[opened["id"]]["name"] == "Saved first"


def test_only_consultants_write(client, eng, join) -> None:
    item = _created(client, eng)
    sam = {"X-OTS-User-Id": "pb110-sam", "X-OTS-User-Role": "stakeholder"}
    join(client, eng, sam, ["sales"])
    assert client.get(_url(eng), headers=sam).status_code == 200
    body = {"expectedUpdatedAt": item["updatedAt"], "name": "Sam's"}
    for reply in (
        client.post(_url(eng), json=FULL, headers=sam),
        client.patch(_url(eng, item["id"]), json=body, headers=sam),
    ):
        assert reply.status_code == 403, reply.text
        assert reply.json()["detail"] == "Only consultants may write initiatives"
    assert _list(client, eng) == {item["id"]: item}


def test_an_initiative_of_another_engagement_is_not_found(client, eng) -> None:
    other = _two_stream_engagement(client, HEADERS)
    item = _created(client, other)
    assert _patch(client, eng, item, name="Reached across").status_code == 404
    assert _list(client, other) == {item["id"]: item}
    assert _patch(client, eng, {**item, "id": "init-none"}).status_code == 404
    client.delete(f"/api/v1/engagements/{other}", headers=HEADERS)
