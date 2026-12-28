"""Who is on an engagement, and who may change it (PB-139)."""

from __future__ import annotations

import importlib
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import text

import test_membership
from test_membership import _headers

membership_api = test_membership.membership_api

LAST_CONSULTANT = (
    "Another consultant who has signed in must be on this engagement first"
)


@pytest.fixture
def api(membership_api, request) -> SimpleNamespace:
    """The engagement `eng`, made by `owner`. Ids carry the test's own name."""
    client = membership_api.client
    prefix = request.node.name[:60]

    def uid(name: str) -> str:
        return f"{prefix}-{name}"

    def sign_in(name: str, role: str = "stakeholder") -> dict[str, str]:
        headers = _headers(uid(name), role)
        assert client.get("/api/v1/engagements", headers=headers).status_code == 200
        return headers

    owner = sign_in("owner", "consultant")
    created = client.post(
        "/api/v1/engagements",
        headers=owner,
        json={"name": prefix, "client": "Acme", "industry": "generic"},
    )
    assert created.status_code == 200
    eng = created.json()["id"]
    url = f"/api/v1/engagements/{eng}"

    def body(name: str, role: str = "stakeholder", units=(), label=None) -> dict:
        return {
            "displayName": label or name.title(),
            "role": role,
            "functionUnits": list(units),
        }

    def add(name: str, role: str = "stakeholder", units=(), label=None, headers=owner):
        return client.post(
            f"{url}/participants",
            headers=headers,
            json={"userId": uid(name), **body(name, role, units, label)},
        )

    def change(name: str, was: dict, now: dict, headers=owner):
        return client.put(
            f"{url}/participants/{uid(name)}",
            headers=headers,
            json={**now, "expected": was},
        )

    def remove(name: str, headers=owner):
        return client.delete(f"{url}/participants/{uid(name)}", headers=headers)

    def stored() -> dict[str, tuple]:
        """The row itself, whoever is on it."""
        from db import get_session
        from db_models import EngagementRow

        with get_session() as session:
            people = session.get(EngagementRow, eng).participants
        return {
            p["userId"].removeprefix(f"{prefix}-"): (
                p["displayName"].removeprefix(f"{prefix}-"),
                p["role"],
                p.get("functionUnits", []),
            )
            for p in people
        }

    return SimpleNamespace(**{k: v for k, v in locals().items() if k != "request"})


def _store(eng: str, participants: list[dict]) -> None:
    """A record as an older version could have left it."""
    from db import get_session
    from db_models import EngagementRow

    with get_session() as session:
        row = session.get(EngagementRow, eng)
        row.participants = participants
        session.add(row)
        session.commit()


def _in_order(eng: str, *calls) -> list[int]:
    """Each call reaches the row while it is locked, one after another.

    Every one has then passed the membership gate, and read whatever it reads
    without a lock, before the first of them can write.
    """
    from db import engine, get_session
    from db_models import EngagementRow

    def waiting() -> int:
        with engine.connect() as connection:
            return connection.execute(
                text(
                    "SELECT count(*) FROM pg_stat_activity "
                    "WHERE wait_event_type = 'Lock' AND datname = current_database()"
                )
            ).scalar_one()

    with ThreadPoolExecutor(len(calls)) as pool:
        with get_session() as holder:
            holder.get(EngagementRow, eng, with_for_update=True)
            pending = []
            for count, call in enumerate(calls, start=1):
                pending.append(pool.submit(call))
                deadline = time.monotonic() + 20
                while waiting() < count:
                    assert time.monotonic() < deadline, f"call {count} never waited"
                    time.sleep(0.02)
            holder.rollback()
        return [future.result().status_code for future in pending]


# --- who can be picked -------------------------------------------------------


def _people(api, search: str = "", headers=None):
    return api.client.get(
        f"{api.url}/people", params={"search": search}, headers=headers or api.owner
    )


def test_people_are_those_who_signed_in_and_are_not_on_it(api) -> None:
    assert _people(api, api.prefix).json() == {"people": [], "total": 0}
    api.sign_in("sam")
    api.sign_in("carla", "consultant")
    api.sign_in("root", "administrator")
    reply = _people(api, api.prefix)
    assert reply.status_code == 200
    found = {p["userId"]: p["role"] for p in reply.json()["people"]}
    # Not the owner, who is on it, and not an administrator (PB-080).
    assert found == {api.uid("sam"): "stakeholder", api.uid("carla"): "consultant"}
    assert reply.json()["total"] == 2
    assert all(p["lastSeenAt"] and p["name"] for p in reply.json()["people"])
    assert api.add("sam").status_code == 200
    left = _people(api, api.prefix).json()["people"]
    assert [p["userId"] for p in left] == [api.uid("carla")]


def test_people_search_is_literal_and_counts_what_it_does_not_show(api) -> None:
    for number in range(52):
        api.sign_in(f"p{number}")
    reply = _people(api, f"{api.prefix.upper()}-P").json()
    assert (len(reply["people"]), reply["total"]) == (50, 52)
    api.sign_in("100%_sure")
    assert _people(api, "100%_").json()["total"] == 1
    assert _people(api, "p%5").json()["total"] == 0


def test_only_a_consultant_on_the_engagement_sees_the_people(api) -> None:
    sam = api.sign_in("sam")
    outsider = api.sign_in("outsider", "consultant")
    assert api.add("sam").status_code == 200
    assert _people(api, headers=sam).status_code == 403
    assert _people(api, headers=outsider).status_code == 404


def test_headers_do_not_overwrite_a_person_a_token_proved(api) -> None:
    from audit import Actor
    from db import get_session
    from db_models import PersonRow
    from membership import record_sign_in

    def person() -> tuple:
        with get_session() as session:
            row = session.get(PersonRow, api.uid("alex"))
            return row.name, row.username, row.role

    def seen(name: str, role: str, verified: bool) -> None:
        record_sign_in(
            Actor(api.uid("alex"), name, role, [], username="alex", verified=verified)
        )

    seen("Demo", "stakeholder", False)
    seen("Alex Morgan", "consultant", True)
    assert person() == ("Alex Morgan", "alex", "consultant")
    seen("Mallory", "administrator", False)
    assert person() == ("Alex Morgan", "alex", "consultant")
    seen("Alex M", "stakeholder", True)
    assert person() == ("Alex M", "alex", "stakeholder")


def test_people_are_found_by_username_too(api) -> None:
    from audit import Actor
    from membership import record_sign_in

    login = f"{api.prefix}-login"
    record_sign_in(Actor(api.uid("x"), "Xenia", "stakeholder", [], username=login))
    assert [p["name"] for p in _people(api, login).json()["people"]] == ["Xenia"]


def test_the_list_is_served_when_the_person_cannot_be_recorded(
    api, monkeypatch, caplog
) -> None:
    import membership

    def broken(*_args, **_kwargs):
        raise RuntimeError("no table")

    monkeypatch.setattr(membership, "_upsert_person", broken)
    reply = api.client.get("/api/v1/engagements", headers=api.owner)
    assert [row["id"] for row in reply.json()] == [api.eng]
    assert "sign-in was not recorded" in caplog.text


# --- hidden after 12 months without a sign-in (PB-160) ----------------------


def _last_seen(api, name: str, days: float) -> None:
    """Move somebody's last sign-in this many days into the past."""
    from db import get_session
    from db_models import PersonRow

    with get_session() as session:
        row = session.get(PersonRow, api.uid(name))
        seen = datetime.now(timezone.utc) - timedelta(days=days)
        row.last_seen_at = seen.isoformat()
        session.add(row)
        session.commit()


def _person(api, name: str) -> tuple[str, str]:
    """(role, last seen) as stored."""
    from db import get_session
    from db_models import PersonRow

    with get_session() as session:
        row = session.get(PersonRow, api.uid(name))
        return row.role, row.last_seen_at


def _offered(api) -> tuple[set[str], int]:
    reply = _people(api, api.prefix)
    assert reply.status_code == 200
    found = reply.json()
    names = {p["userId"].removeprefix(f"{api.prefix}-") for p in found["people"]}
    return names, found["total"]


def test_people_absent_for_12_months_are_hidden_until_they_sign_in(api) -> None:
    for name in ("recent", "almost", "gone"):
        api.sign_in(name)
    _last_seen(api, "almost", 365.9)  # a leap year's 12 months are 366 days
    _last_seen(api, "gone", 366.1)
    assert _offered(api) == ({"recent", "almost"}, 2)
    api.sign_in("gone")
    assert _offered(api) == ({"recent", "almost", "gone"}, 3)


def test_long_absence_changes_nothing_for_someone_on_the_engagement(api) -> None:
    sam = api.sign_in("sam")
    api.sign_in("carla", "consultant")
    assert api.add("sam", units=["sales"]).status_code == 200
    assert api.add("carla", "consultant").status_code == 200
    _last_seen(api, "sam", 900)
    _last_seen(api, "carla", 900)

    listed = api.client.get(api.url, headers=api.owner).json()["participants"]
    assert {p["userId"] for p in listed} == {
        api.uid(name) for name in ("owner", "sam", "carla")
    }
    was, now = api.body("sam", units=["sales"]), api.body("sam", units=["finance"])
    assert api.change("sam", was, now).status_code == 200
    assert api.client.get(api.url, headers=sam).status_code == 200
    # Carla still counts as the consultant who remains.
    assert api.remove("owner").status_code == 200


def test_someone_hidden_can_still_be_added(api) -> None:
    api.sign_in("sam")
    _last_seen(api, "sam", 900)
    assert _offered(api) == (set(), 0)
    assert api.add("sam").status_code == 200


def test_opening_an_engagement_counts_as_being_seen(api) -> None:
    carla = api.sign_in("carla", "consultant")
    # A consultant by sign-in, recorded as a stakeholder on this engagement.
    assert api.add("carla", "stakeholder").status_code == 200
    _last_seen(api, "carla", 900)
    before = datetime.now(timezone.utc).isoformat()
    assert api.client.get(api.url, headers=carla).status_code == 200
    role, seen = _person(api, "carla")
    assert seen >= before
    assert role == "consultant"


def test_the_engagement_is_served_when_the_person_cannot_be_recorded(
    api, monkeypatch, caplog
) -> None:
    import membership

    def broken(*_args, **_kwargs):
        raise RuntimeError("no table")

    monkeypatch.setattr(membership, "_upsert_person", broken)
    reply = api.client.get(api.url, headers=api.owner)
    assert (reply.status_code, reply.json()["id"]) == (200, api.eng)
    assert "sign-in was not recorded" in caplog.text


def test_demo_people_stop_being_seen_once_sign_in_is_required(api, monkeypatch) -> None:
    import audit

    demo = api.sign_in("demo")
    _last_seen(api, "demo", 300)
    before = _person(api, "demo")
    monkeypatch.setattr(audit, "AUTH_MODE", "required")
    for url in ("/api/v1/engagements", api.url):
        assert api.client.get(url, headers=demo).status_code == 401
    assert _person(api, "demo") == before


# --- add, change, remove -----------------------------------------------------


def test_add_stores_the_person_once(api) -> None:
    api.sign_in("sam")
    added = api.add("sam", units=["sales", "sales", "finance"], label="  Sam Hill ")
    assert added.status_code == 200, added.text
    sam = ("Sam Hill", "stakeholder", ["sales", "finance"])
    assert api.stored()["sam"] == sam
    again = api.add("sam", units=["operations"], label="Other")
    assert again.status_code == 409
    assert again.json()["detail"] == "This person is already on this engagement"
    assert api.stored()["sam"] == sam


@pytest.mark.parametrize(
    ("fields", "status", "said"),
    [
        ({"userId": "nobody"}, 409, "This person has not signed in yet"),
        ({"userId": "   "}, 409, "This person has not signed in yet"),
        ({"functionUnits": ["sales", "astrology"]}, 422, "astrology"),
        ({"displayName": "   "}, 422, "displayName"),
        ({"displayName": "x" * 121}, 422, "displayName"),
        ({"role": "administrator"}, 422, "role"),
        ({"role": "consultant"}, 409, "signs in as a stakeholder"),
    ],
)
def test_add_refuses_and_stores_nothing(api, fields, status, said) -> None:
    api.sign_in("sam")
    reply = api.client.post(
        f"{api.url}/participants",
        headers=api.owner,
        json={"userId": api.uid("sam"), **api.body("sam"), **fields},
    )
    assert reply.status_code == status, reply.text
    assert said in reply.text
    assert set(api.stored()) == {"owner"}


def test_an_administrator_cannot_be_added(api) -> None:
    api.sign_in("root", "administrator")
    reply = api.add("root")
    assert reply.status_code == 409
    assert "administrator" in reply.json()["detail"]


def test_change_replaces_only_the_record_the_editor_saw(api) -> None:
    api.sign_in("sam")
    api.sign_in("eve")
    assert api.add("sam", units=["sales"]).status_code == 200
    assert api.add("eve").status_code == 200
    was = api.body("sam", units=["sales"])
    mine = api.body("sam", units=["finance"], label="Sam Hill")
    assert api.change("sam", was, mine).status_code == 200
    stored = ("Sam Hill", "stakeholder", ["finance"])
    assert api.stored()["sam"] == stored
    # A second editor who opened the form before that save.
    theirs = api.body("sam", units=["operations"])
    late = api.change("sam", was, theirs)
    assert late.status_code == 409
    assert "changed by someone else" in late.json()["detail"]
    assert api.stored()["sam"] == stored
    # Having seen it, they may still decide.
    assert api.change("sam", mine, theirs).status_code == 200
    assert api.stored()["sam"] == ("Sam", "stakeholder", ["operations"])
    assert list(api.stored()) == ["owner", "sam", "eve"]


def test_change_follows_the_rules_of_add(api) -> None:
    api.sign_in("sam")
    api.sign_in("ben")
    was = api.body("sam")
    assert api.add("sam").status_code == 200
    assert (
        api.change("sam", was, api.body("sam", units=["astrology"])).status_code == 422
    )
    raised = api.change("sam", was, api.body("sam", "consultant"))
    assert raised.status_code == 409
    assert "signs in as a stakeholder" in raised.json()["detail"]
    assert api.change("ben", api.body("ben"), api.body("ben")).status_code == 404
    assert api.stored()["sam"] == ("Sam", "stakeholder", [])


def test_remove_ends_access_and_keeps_what_they_wrote(api) -> None:
    sam = api.sign_in("sam")
    assert api.add("sam").status_code == 200
    comment = api.client.post(
        "/api/v1/comments",
        headers=sam,
        json={
            "engagementId": api.eng,
            "streamType": "o2c",
            "targetId": "t",
            "targetLabel": "T",
            "body": "keep me",
        },
    )
    assert comment.status_code == 200
    approval = api.client.patch(
        f"{api.url}/streams/o2c/approval",
        headers=sam,
        json={"approvalStatus": "approved"},
    )
    assert approval.status_code == 200
    assert api.remove("sam").status_code == 200
    assert set(api.stored()) == {"owner"}
    assert api.client.get(api.url, headers=sam).status_code == 404
    assert api.remove("sam").status_code == 404

    comments = api.client.get(f"/api/v1/comments/{api.eng}/o2c", headers=api.owner)
    assert [(c["body"], c["authorName"]) for c in comments.json()] == [
        ("keep me", api.uid("sam"))
    ]
    streams = api.client.get(api.url, headers=api.owner).json()["valueStreams"]
    assert [s["approvalStatus"] for s in streams if s["type"] == "o2c"] == ["approved"]


def test_each_write_is_audited_with_what_changed(api) -> None:
    api.sign_in("sam")
    was, now = api.body("sam", units=["sales"]), api.body("sam", units=["finance"])
    assert api.add("sam", units=["sales"]).status_code == 200
    assert api.change("sam", was, now).status_code == 200
    assert api.remove("sam").status_code == 200
    events = api.client.get(f"/api/v1/audit/{api.eng}", headers=api.owner).json()
    assert [
        (e["action"], e["artefactId"], e["detail"])
        for e in reversed(events)
        if e["artefactType"] == "participant"
    ] == [
        ("participant.added", api.uid("sam"), was),
        ("participant.changed", api.uid("sam"), {"from": was, "to": now}),
        ("participant.removed", api.uid("sam"), now),
    ]


# --- never without a consultant ----------------------------------------------


def _own(api) -> dict:
    return {**api.body("owner", "consultant"), "displayName": api.uid("owner")}


def test_the_last_consultant_stays_and_stays_a_consultant(api) -> None:
    api.sign_in("sam")
    assert api.add("sam").status_code == 200
    before = api.stored()
    for reply in (
        api.remove("owner"),
        api.change("owner", _own(api), {**_own(api), "role": "stakeholder"}),
    ):
        assert reply.status_code == 409
        assert reply.json()["detail"] == LAST_CONSULTANT
    assert api.stored() == before


def test_a_consultant_on_the_record_who_cannot_act_does_not_count(api) -> None:
    """Never signed in, or signs in as a stakeholder: nobody would be left."""
    api.sign_in("sam")
    for name in ("ghost", "sam"):
        other = {**api.body(name, "consultant"), "userId": api.uid(name)}
        _store(api.eng, [{**_own(api), "userId": api.uid("owner")}, other])
        refused = api.remove("owner")
        assert refused.status_code == 409, name
        assert refused.json()["detail"] == LAST_CONSULTANT


def test_a_consultant_may_leave_or_step_down_when_another_is_there(api) -> None:
    carla = api.sign_in("carla", "consultant")
    assert api.add("carla", "consultant").status_code == 200
    down = api.change("owner", _own(api), {**_own(api), "role": "stakeholder"})
    assert down.status_code == 200
    # Now Carla is the last one, though the owner signs in as a consultant.
    assert api.remove("carla", headers=carla).status_code == 409
    back = api.change(
        "owner", {**_own(api), "role": "stakeholder"}, _own(api), headers=carla
    )
    assert back.status_code == 200
    assert api.remove("carla", headers=carla).status_code == 200
    assert set(api.stored()) == {"owner"}


@pytest.mark.parametrize("role", ["stakeholder", "administrator"])
def test_only_a_consultant_creates_an_engagement(api, role) -> None:
    reply = api.client.post(
        "/api/v1/engagements",
        headers=_headers(api.uid("other"), role),
        json={"name": "No", "client": "No", "industry": "generic"},
    )
    assert reply.status_code == 403


# --- two people at once ------------------------------------------------------


def test_two_adds_at_once_are_both_stored(api) -> None:
    api.sign_in("sam")
    api.sign_in("eve")
    assert _in_order(api.eng, lambda: api.add("sam"), lambda: api.add("eve")) == [
        200,
        200,
    ]
    assert set(api.stored()) == {"owner", "sam", "eve"}


def test_two_consultants_removing_each_other_leave_one(api) -> None:
    carla = api.sign_in("carla", "consultant")
    assert api.add("carla", "consultant").status_code == 200
    replies = _in_order(
        api.eng,
        lambda: api.remove("carla"),
        lambda: api.remove("owner", headers=carla),
    )
    assert replies == [200, 404]
    assert set(api.stored()) == {"owner"}


def test_a_consultant_demoted_while_waiting_does_not_write(api) -> None:
    carla = api.sign_in("carla", "consultant")
    api.sign_in("sam")
    was = api.body("carla", "consultant")
    assert api.add("carla", "consultant").status_code == 200
    replies = _in_order(
        api.eng,
        lambda: api.change("carla", was, {**was, "role": "stakeholder"}),
        lambda: api.add("sam", headers=carla),
    )
    assert replies == [200, 403]
    assert set(api.stored()) == {"owner", "carla"}


def test_a_function_does_not_leave_the_directory_while_it_is_given(api) -> None:
    api.sign_in("sam")
    engagement = api.client.get(api.url, headers=api.owner).json()
    config = {
        "industry": engagement["industry"],
        "enterpriseFunctions": [
            f for f in engagement["enterpriseFunctions"] if f["id"] != "sales"
        ],
        "valueStreams": [
            {"type": s["type"], "label": s["label"], "enabled": True}
            for s in engagement["valueStreams"]
        ],
    }
    replies = _in_order(
        api.eng,
        lambda: api.add("sam", units=["sales"]),
        lambda: api.client.patch(f"{api.url}/config", headers=api.owner, json=config),
    )
    directory = api.client.get(api.url, headers=api.owner).json()["functionUnits"]
    assert replies == [200, 409]
    assert "sales" in directory


# --- the lower role wins -----------------------------------------------------


def test_the_lower_of_the_two_roles_applies() -> None:
    from membership import engagement_role

    assert {
        (signed_in, recorded): engagement_role(signed_in, recorded)
        for signed_in in ("consultant", "stakeholder", "administrator")
        for recorded in ("consultant", "stakeholder", None)
    } == {
        ("consultant", "consultant"): "consultant",
        ("consultant", "stakeholder"): "stakeholder",
        ("consultant", None): "consultant",
        ("stakeholder", "consultant"): "stakeholder",
        ("stakeholder", "stakeholder"): "stakeholder",
        ("stakeholder", None): "stakeholder",
        ("administrator", "consultant"): "administrator",
        ("administrator", "stakeholder"): "administrator",
        ("administrator", None): "administrator",
    }


def test_a_consultant_recorded_as_a_stakeholder_is_one_everywhere(api) -> None:
    carla = api.sign_in("carla", "consultant")
    api.sign_in("sam")
    assert api.add("carla", units=["sales"]).status_code == 200

    def comment(unit: str, headers: dict) -> object:
        return api.client.post(
            "/api/v1/comments",
            headers=headers,
            json={
                "engagementId": api.eng,
                "streamType": "o2c",
                "targetId": "t",
                "targetLabel": "T",
                "functionUnit": unit,
                "body": "b",
            },
        )

    mine = comment("sales", carla)
    assert (mine.status_code, mine.json()["role"]) == (200, "stakeholder")
    assert comment("finance", carla).status_code == 403
    assert api.add("sam", headers=carla).status_code == 403

    # These name a child, not the engagement, so the gate alone cannot know.
    model = "/api/v1/process-model"
    scope = {"engagementId": api.eng}
    actor = api.client.post(
        f"{model}/actors",
        headers=api.owner,
        json={"name": "Desk", "functionUnit": "sales", **scope},
    ).json()["id"]
    method = api.client.post(
        f"{model}/methods",
        headers=api.owner,
        json={"name": "Bill", "actorId": actor, "params": [], **scope},
    )
    assert method.status_code == 200, method.text
    calls = [
        ("POST", f"/api/v1/comments/{mine.json()['id']}/resolve", 200),
        ("DELETE", f"{model}/methods/{method.json()['id']}", 204),
        ("DELETE", f"{model}/actors/{actor}", 204),
    ]
    for verb, path, _ in calls:
        assert api.client.request(verb, path, headers=carla).status_code == 403, path
    for verb, path, status in calls:
        reply = api.client.request(verb, path, headers=api.owner)
        assert reply.status_code == status, path


def test_a_removed_person_waiting_in_a_thread_is_not_left_behind(api) -> None:
    """The scope of one request does not leak into the next."""
    sam = api.sign_in("sam")
    assert api.add("sam", units=["sales"]).status_code == 200
    seen: list[int] = []
    threads = [
        threading.Thread(
            target=lambda h=headers: seen.append(
                api.client.get(f"{api.url}/people", headers=h).status_code
            )
        )
        for headers in (sam, api.owner) * 6
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert (seen.count(200), seen.count(403)) == (6, 6)


# --- the PDF -----------------------------------------------------------------


def test_a_name_is_text_in_the_pdf(api, monkeypatch) -> None:
    api.sign_in("sam")
    name = "Sam <b>& Co</i>"
    assert api.add("sam", label=name).status_code == 200
    # Another module may have imported it against its own database.
    monkeypatch.setitem(sys.modules, "export_router", None)
    del sys.modules["export_router"]
    export = importlib.import_module("export_router")
    texts: list[str] = []
    original = export.Paragraph

    def paragraph(body, style):
        texts.append(body)
        return original(body, style)

    monkeypatch.setattr(export, "Paragraph", paragraph)
    app = FastAPI()
    app.include_router(export.router)
    with TestClient(app, raise_server_exceptions=False) as client:
        reply = client.get(f"{api.url}/export.pdf", headers=api.owner)
    assert reply.status_code == 200, reply.text
    assert reply.content.startswith(b"%PDF-")
    assert any("Sam &lt;b&gt;&amp; Co&lt;/i&gt;" in body for body in texts)
