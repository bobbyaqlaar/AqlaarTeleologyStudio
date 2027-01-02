"""PB-108: a client's applications and platforms, and what names them.

Requests go through the routes. What they stored is read with SQL, so a check
shares no code with what it checks. The vendor names come from a copy of the
list as it was before this change.
"""

from __future__ import annotations

import asyncio
import json
import random
import re
import uuid
from collections.abc import Callable, Iterator
from pathlib import Path
from types import ModuleType, SimpleNamespace
from urllib.parse import quote

import httpx
import pytest
import sqlalchemy as sa
from alembic import command
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlmodel import Session

import bpmn_edit
import db
import db_models
import process_router
from test_connector_write_gate import _use_extractor
from test_first_visit_race import _second_visit

VENDORS = {
    item["id"]: item
    for item in json.loads(
        (Path(__file__).parent / "fixtures/vendor_list_12d7173.json").read_text()
    )
}
BEFORE = "v160d6e7f8a9"
TABLE_MADE = "w170e7f8a9b0"  # slice A
ON_INITIATIVES = "x180f8a9b0c1"  # slice B
PLATFORMS_TOO = "y190a9b0c1d2"  # slice C
STREAM = "o2c"
NAMES = {"Task_1": "Capture order", "Task_2": "Approve & bill"}


def _xml(*task_ids: str) -> str:
    tasks = "".join(
        f'<bpmn:task id="{i}" name="{NAMES[i].replace("&", "&amp;")}" />'
        for i in task_ids
    )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n<bpmn:definitions '
        'xmlns:bpmn="http://www.omg.org/spec/BPMN/20100524/MODEL">'
        f'<bpmn:process id="P" isExecutable="false">{tasks}</bpmn:process>'
        "</bpmn:definitions>"
    )


def _headers(user: str, role: str) -> dict[str, str]:
    return {
        "X-OTS-User-Id": user,
        "X-OTS-User-Name": user,
        "X-OTS-User-Role": role,
    }


CONSULTANT = _headers("inv-consultant", "consultant")
SALES = _headers("inv-sales", "stakeholder")
STRANGER = _headers("inv-stranger", "consultant")


@pytest.fixture(scope="module")
def client() -> Iterator[TestClient]:
    from main import app

    yield TestClient(app, raise_server_exceptions=False)


def _sql(statement: str, **values: object) -> list[dict]:
    with db.engine.connect() as connection:
        return [dict(r) for r in connection.execute(text(statement), values).mappings()]


def _write(statement: str, **values: object) -> None:
    with db.engine.begin() as connection:
        connection.execute(text(statement), values)


def _digest(*skipped: str) -> dict[str, str]:
    """Every row of every table, as one hash a table."""
    tables = [
        row["tablename"]
        for row in _sql("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")
    ]
    assert len(tables) > 20
    return {
        table: _sql(
            "SELECT md5(coalesce(string_agg(r, '|' ORDER BY r), '')) AS d "
            f'FROM (SELECT to_jsonb(t)::text AS r FROM "{table}" t) rows'
        )[0]["d"]
        for table in tables
        if table not in {"people", *skipped}  # people: who was seen last
    }


class Engagement:
    """Order to Cash and Procure to Pay, two steps each; Task_1 is in Sales."""

    def __init__(self, client: TestClient) -> None:
        self.client = client
        self.id = f"eng-{uuid.uuid4().hex[:12]}"
        stamp = db.now_iso()
        with Session(db.engine) as session:
            session.add(
                db_models.EngagementRow(
                    id=self.id,
                    name="Inventory",
                    client="Zeta",
                    participants=[
                        {"userId": "inv-consultant", "role": "consultant"},
                        {
                            "userId": "inv-sales",
                            "role": "stakeholder",
                            "functionUnits": ["sales"],
                        },
                    ],
                    function_units=["sales", "finance", "it"],
                    value_streams_config=[
                        {"type": STREAM, "label": "Order to Cash", "enabled": True},
                        {"type": "p2p", "label": "Buying", "enabled": True},
                    ],
                    created_at=stamp,
                    updated_at=stamp,
                )
            )
            session.flush()
            for stream in (STREAM, "p2p"):
                session.add(
                    db_models.ValueStreamRow(
                        id=f"stream-{uuid.uuid4().hex[:12]}",
                        engagement_id=self.id,
                        type=stream,
                        baseline_id="b",
                        baseline_loaded=True,
                    )
                )
                session.add(
                    db_models.ProcessStateRow(
                        engagement_id=self.id,
                        stream_type=stream,
                        bpmn_xml=_xml("Task_1", "Task_2"),
                        element_meta={"Task_1": {"functionUnit": "sales"}},
                        updated_at=stamp,
                    )
                )
            session.commit()

    def call(
        self, verb: str, path: str, body: object = None, by: dict = CONSULTANT
    ) -> httpx.Response:
        return self.client.request(verb, f"/api/v1{path}", json=body, headers=by)

    def ok(self, verb: str, path: str, body: object = None, by: dict = CONSULTANT):
        answer = self.call(verb, path, body, by)
        assert answer.status_code < 300, answer.text
        return answer.json() if answer.content else None

    # The inventory
    def add(
        self, name: str = "Policy Admin", kind: str = "applications", **facts: object
    ) -> dict:
        return self.ok("POST", self.path(kind=kind), {"name": name, **facts})

    def path(self, entry_id: str = "", kind: str = "applications") -> str:
        base = f"/inventory/{self.id}/{kind}"
        return f"{base}/{entry_id}" if entry_id else base

    def edit(
        self, entry: dict, kind: str = "applications", **changes: object
    ) -> httpx.Response:
        body = {"expectedUpdatedAt": entry["updatedAt"], **changes}
        return self.call("PATCH", self.path(entry["id"], kind), body)

    def listed(self, by: dict = CONSULTANT) -> dict:
        return self.ok("GET", f"/inventory/{self.id}", by=by)

    # The steps
    def tag(
        self,
        *ids: str,
        step: str = "Task_1",
        stream: str = STREAM,
        by=CONSULTANT,
        **more,
    ) -> httpx.Response:
        return self.call(
            "PATCH",
            f"/process/{self.id}/{stream}/elements/{step}",
            {"systems": list(ids), **more},
            by,
        )

    def meta(self, stream: str = STREAM) -> dict:
        return _sql(
            "SELECT element_meta AS m FROM process_states "
            "WHERE engagement_id = :e AND stream_type = :s",
            e=self.id,
            s=stream,
        )[0]["m"]

    def tags(self, step: str = "Task_1", stream: str = STREAM) -> list[str]:
        return self.meta(stream).get(step, {}).get("systems", [])

    # The initiatives
    def initiatives(self, initiative_id: str = "") -> str:
        base = f"/solutions/{self.id}/initiatives"
        return f"{base}/{initiative_id}" if initiative_id else base

    def initiative(self, app: str, effect: str, name: str = "Claims desk") -> dict:
        """One that names this application, which is added when it is a new name."""
        there = {row["name"]: app_id for app_id, row in self.stored().items()}
        app_id = there.get(app) or self.add(app)["id"]
        return self.ok(
            "POST",
            self.initiatives(),
            {
                "name": name,
                "streams": [STREAM],
                "applications": [{"applicationId": app_id, "effect": effect}],
            },
        )

    def decide(self, item: dict, status: str) -> dict:
        path = self.initiatives(item["id"]) + "/status"
        return self.ok("POST", path, {"status": status})

    def stored(self, kind: str = "applications") -> dict[str, dict]:
        rows = _sql(f"SELECT * FROM {kind} WHERE engagement_id = :e", e=self.id)
        return {row["id"]: row for row in rows}

    def audit(self, action: str) -> list[dict]:
        return _sql(
            "SELECT * FROM audit_events WHERE engagement_id = :e AND action = :a "
            "ORDER BY id",
            e=self.id,
            a=action,
        )


@pytest.fixture
def eng(client: TestClient) -> Engagement:
    return Engagement(client)


def _tags_without_an_application(*engagement_ids: str) -> list[dict]:
    return _sql(
        """
        SELECT p.engagement_id, p.stream_type, m.key AS step, t.tag
        FROM process_states p
        CROSS JOIN LATERAL jsonb_each(p.element_meta) m
        CROSS JOIN LATERAL jsonb_array_elements_text(
          CASE WHEN jsonb_typeof(m.value -> 'systems') = 'array'
               THEN m.value -> 'systems' ELSE '[]'::jsonb END) AS t(tag)
        WHERE p.engagement_id = ANY(:ids) AND btrim(t.tag) <> ''
          AND NOT EXISTS (SELECT 1 FROM applications a
                          WHERE a.engagement_id = p.engagement_id AND a.id = t.tag)
        """,
        ids=list(engagement_ids),
    )


def _named_without_an_application(*engagement_ids: str) -> list[dict]:
    """By an initiative. Also one that is named twice."""
    return _sql(
        """
        SELECT i.id, n.item ->> 'applicationId' AS application
        FROM initiatives i
        CROSS JOIN LATERAL jsonb_array_elements(i.applications) AS n(item)
        LEFT JOIN applications a ON a.engagement_id = i.engagement_id
                                AND a.id = n.item ->> 'applicationId'
        WHERE i.engagement_id = ANY(:ids)
        GROUP BY i.id, n.item ->> 'applicationId'
        HAVING count(a.id) <> 1
        """,
        ids=list(engagement_ids),
    )


def _on_a_platform_that_is_not_there(*engagement_ids: str) -> list[dict]:
    """Also one that an application names twice."""
    return _sql(
        """
        SELECT a.id, n.platform
        FROM applications a
        CROSS JOIN LATERAL jsonb_array_elements_text(a.platform_ids) AS n(platform)
        LEFT JOIN platforms p ON p.engagement_id = a.engagement_id
                             AND p.id = n.platform
        WHERE a.engagement_id = ANY(:ids)
        GROUP BY a.id, n.platform
        HAVING count(p.id) <> 1
        """,
        ids=list(engagement_ids),
    )


# --- What was there before -------------------------------------------------


def test_the_vendor_list_is_the_one_the_screens_had(eng: Engagement) -> None:
    offered = eng.listed()["suggestions"]
    # The owner's choice: a client's own application has a name now.
    assert offered == [v for v in VENDORS.values() if v["id"] != "custom"]


# Random, because Postgres would compress a repeated letter.
LONG = "".join(random.Random(1).choices("abcdefghijklmnopqrstuvwxyz0123456789", k=9000))


def _old_tags(seed: int) -> list[object]:
    """What a step could hold: the route took any text at all."""
    rng = random.Random(seed)
    odd = ["Salesforce", "SALESFORCE", "salesforce ", "My tool", "", "  ", "x" * 300]
    pool = [*VENDORS, *odd]
    return [rng.choice(pool) for _ in range(rng.randint(0, 6))]


def test_old_tags_become_applications_and_no_step_changes(client: TestClient) -> None:
    engagements = [Engagement(client) for _ in range(12)]
    ids = [e.id for e in engagements]
    config = db._alembic_config()
    command.downgrade(config, BEFORE)
    try:
        assert not sa.inspect(db.engine).has_table("applications")
        used: dict[str, set[str]] = {}
        for index, one in enumerate(engagements):
            tags = [_old_tags(index * 4 + n) for n in range(4)]
            if index == 0:
                tags[0] = list(VENDORS)  # every vendor at least once
            used[one.id] = {str(t) for step in tags for t in step if str(t).strip()}
            for n, stream in enumerate((STREAM, "p2p")):
                _write(
                    "UPDATE process_states SET element_meta = CAST(:m AS jsonb) "
                    "WHERE engagement_id = :e AND stream_type = :s",
                    e=one.id,
                    s=stream,
                    m=json.dumps(
                        {
                            "Task_1": {"systems": tags[2 * n]},
                            "Task_2": {"systems": tags[2 * n + 1], "label": "L"},
                            "Bare": {"systems": [LONG]} if (index, n) == (1, 1) else {},
                            "Empty": {"systems": None},
                        }
                    ),
                )
        before = _digest("alembic_version")
        command.upgrade(config, TABLE_MADE)
        after = _digest("alembic_version", "applications")
    finally:
        command.upgrade(config, "head")

    assert after == before
    # A tag too long for an index entry does not stop the upgrade.
    left = _tags_without_an_application(*ids)
    assert left == [
        {"engagement_id": ids[1], "stream_type": "p2p", "step": "Bare", "tag": LONG}
    ]
    compared = 0
    for one in engagements:
        stored = one.stored()
        assert set(stored) == used[one.id]
        for app_id, row in stored.items():
            if app_id in VENDORS:
                assert row["name"] == VENDORS[app_id]["name"]
            else:
                assert app_id.strip() in row["name"]
            # Nobody said any of this, so nothing is claimed.
            for fact in ("owner_function", "owner_contact", "origin", "in_use_since"):
                assert row[fact] is None, fact
            assert row["in_use_since_approximate"] is False
            compared += 1
        # The screen reads them all.
        assert {a["id"] for a in one.listed()["applications"]} == used[one.id]
    assert compared > len(VENDORS)


def test_an_initiative_there_already_names_no_application(eng: Engagement) -> None:
    item = eng.initiative("Ledger", "replaces")
    config = db._alembic_config()
    command.downgrade(config, TABLE_MADE)
    try:
        columns = sa.inspect(db.engine).get_columns("initiatives")
        assert "applications" not in {column["name"] for column in columns}
        before = _digest("alembic_version")
        command.upgrade(config, ON_INITIATIVES)
        after = _digest("alembic_version", "initiatives")
    finally:
        command.upgrade(config, "head")
    assert after == {t: d for t, d in before.items() if t != "initiatives"}
    stored = _sql("SELECT applications FROM initiatives")
    assert stored and all(row["applications"] == [] for row in stored)
    [listed] = eng.ok("GET", eng.initiatives())
    assert listed == {**item, "applications": []}


def test_an_application_there_already_has_no_known_platform(eng: Engagement) -> None:
    own = eng.add(
        "Ledger", origin="built", platformIds=[eng.add(kind="platforms")["id"]]
    )
    config = db._alembic_config()
    command.downgrade(config, ON_INITIATIVES)
    try:
        assert not sa.inspect(db.engine).has_table("platforms")
        before = _digest("alembic_version")
        kept = eng.stored()
        assert "platform_ids" not in kept[own["id"]]
        command.upgrade(config, PLATFORMS_TOO)
        after = _digest("alembic_version", "applications", "platforms")
    finally:
        command.upgrade(config, "head")
    assert after == {t: d for t, d in before.items() if t != "applications"}
    assert eng.stored() == {own["id"]: {**kept[own["id"]], "platform_ids": []}}
    listed = eng.listed()
    assert listed["applications"] == [{**own, "platformIds": []}]
    assert listed["platforms"] == []


# --- Adding ------------------------------------------------------------------


LISTS = pytest.mark.parametrize("kind", ["applications", "platforms"])


@LISTS
def test_a_consultant_records_something_with_its_facts(
    eng: Engagement, kind: str
) -> None:
    made = eng.add(
        "  Policy   Admin v3 ",
        kind,
        ownerFunction="finance",
        ownerContact="Claims Ops, J. Smith",
        origin="built",
        inUseSince="2009-03-14",
        inUseSinceApproximate=True,
    )
    prefix = {"applications": "app", "platforms": "plat"}[kind]
    assert re.fullmatch(prefix + r"-[0-9a-f]{12}", made["id"])
    row = eng.stored(kind)[made["id"]]
    facts = {
        "name": ("name", "Policy Admin v3"),
        "ownerFunction": ("owner_function", "finance"),
        "ownerContact": ("owner_contact", "Claims Ops, J. Smith"),
        "origin": ("origin", "built"),
        "inUseSinceApproximate": ("in_use_since_approximate", True),
    }
    for field, (column, value) in facts.items():
        assert made[field] == value, field
        assert row[column] == value, column
    assert made["inUseSince"] == "2009-03-14" == str(row["in_use_since"])
    both = {"applications": [], "platforms": [], kind: [made]}
    assert {name: eng.listed()[name] for name in both} == both
    one = kind.removesuffix("s")
    [event] = eng.audit(f"{one}.added")
    assert (event["artefact_type"], event["artefact_id"]) == (one, made["id"])
    assert event["detail"] == {"name": "Policy Admin v3"}


@LISTS
def test_what_nobody_said_is_not_known(eng: Engagement, kind: str) -> None:
    made = eng.add("Bare", kind)
    for fact in ("ownerFunction", "ownerContact", "origin", "inUseSince"):
        assert made[fact] is None, fact
    assert made["inUseSinceApproximate"] is False


def test_a_vendor_typed_by_name_is_the_vendor(eng: Engagement) -> None:
    assert eng.add("salesFORCE")["id"] == "salesforce"
    assert "salesforce" not in {s["id"] for s in eng.listed()["suggestions"]}
    # Renamed, its id is taken. The vendor's name then gets an id of its own.
    assert eng.edit(eng.listed()["applications"][0], name="CRM North").is_success
    assert "salesforce" not in {s["id"] for s in eng.listed()["suggestions"]}
    again = eng.add("Salesforce")
    assert again["id"].startswith("app-")
    # A suggestion that would be the same name twice is not offered.
    assert eng.edit(again, name="workday").is_success
    assert "workday" not in {s["id"] for s in eng.listed()["suggestions"]}


BAD_FACTS = [
    {"name": ""},
    {"name": "   "},
    {"name": "x" * 121},
    {"name": "a\x00b"},
    {"name": "a\ud800b"},
    {"ownerContact": "x" * 121},
    {"ownerContact": "a\x07b"},
    {"ownerFunction": "not-here"},
    {"origin": "stolen"},
    {"inUseSince": "someday"},
    {"inUseSince": "9999-01-01"},
    {"inUseSince": "0209-03-14"},
    {"inUseSinceApproximate": True},
    {"colour": "red"},
]


@LISTS
@pytest.mark.parametrize("bad", BAD_FACTS, ids=lambda bad: ascii(bad)[:40])
def test_a_bad_fact_is_refused_and_nothing_is_stored(
    eng: Engagement, bad: dict, kind: str
) -> None:
    kept = eng.add("Kept", kind)
    before = _digest()
    # As the browser sends it: a lone surrogate is legal in JSON.
    for verb, path, body in (
        ("POST", eng.path(kind=kind), {"name": "New", **bad}),
        (
            "PATCH",
            eng.path(kept["id"], kind),
            {"expectedUpdatedAt": kept["updatedAt"], **bad},
        ),
    ):
        answer = eng.client.request(
            verb,
            f"/api/v1{path}",
            content=json.dumps(body),
            headers={**CONSULTANT, "Content-Type": "application/json"},
        )
        assert answer.status_code == 422, (verb, answer.text)
    assert _digest() == before


def test_one_name_is_one_platform_and_can_be_an_application_too(
    client: TestClient, eng: Engagement
) -> None:
    """A vendor's name too: ServiceNow can be in both lists, as two entries."""
    # How another client writes it is not in the answer.
    Engagement(client).add("SERVICEnow", "platforms")
    first = eng.add("ServiceNow", "platforms")
    assert first["id"].startswith("plat-")
    other = eng.add("Mainframe", "platforms")
    assert eng.add("ServiceNow")["id"] == "servicenow"
    eng.add("Ledger")
    before = _digest()
    for refused in (
        eng.call("POST", eng.path(kind="platforms"), {"name": "serviceNOW"}),
        eng.edit(other, "platforms", name="SERVICENOW"),
    ):
        assert refused.status_code == 409, refused.text
        assert "“ServiceNow”" in refused.json()["detail"]
    assert _digest() == before
    # Only a platform of that name is in the way.
    assert eng.edit(other, "platforms", name="Ledger").is_success


def test_one_name_is_one_application(eng: Engagement) -> None:
    eng.add("Policy Admin")
    other = eng.add("Billing")
    before = _digest()
    for refused in (
        eng.call("POST", eng.path(), {"name": "policy  ADMIN"}),
        eng.edit(other, name="POLICY admin"),
        eng.tag(newApplication={"name": "Policy admin"}),
    ):
        assert refused.status_code == 409, refused.text
        assert "“Policy Admin”" in refused.json()["detail"]
    assert _digest() == before
    # Its own name in another case is a rename, not a second one.
    assert eng.edit(other, name="BILLING").json()["name"] == "BILLING"


def test_two_people_add_the_same_name_at_once(eng: Engagement) -> None:
    def first(session: Session) -> None:
        session.execute(
            text(
                "INSERT INTO applications (engagement_id, id, name, "
                "in_use_since_approximate, created_at, updated_at) "
                "VALUES (:e, 'app-first', 'Ledger', false, 'x', 'x')"
            ),
            {"e": eng.id},
        )

    answer = _second_visit(
        first, lambda: eng.call("POST", eng.path(), {"name": "LEDGER"})
    )
    assert answer.status_code == 409, answer.text
    assert set(eng.stored()) == {"app-first"}


# --- Editing -----------------------------------------------------------------


@LISTS
def test_an_edit_changes_what_was_sent_and_nothing_else(
    eng: Engagement, kind: str
) -> None:
    opened = eng.add(
        "Ledger",
        kind,
        ownerFunction="finance",
        ownerContact="Pat Secret",
        origin="bought",
        inUseSince="2011-05-01",
        inUseSinceApproximate=True,
    )
    changed = eng.edit(opened, kind, name="General Ledger", origin=None)
    assert changed.status_code == 200, changed.text
    after = changed.json()
    assert after["updatedAt"] != opened["updatedAt"]
    assert after == {
        **opened,
        "name": "General Ledger",
        "origin": None,
        "updatedAt": after["updatedAt"],
    }
    assert eng.listed()[kind] == [after]
    cleared = eng.edit(after, kind, ownerContact=None, inUseSince=None)
    # The mark says something about a date, so it goes with it only when asked.
    assert cleared.status_code == 422, cleared.text
    cleared = eng.edit(
        after, kind, ownerContact=" ", inUseSince=None, inUseSinceApproximate=False
    ).json()
    assert cleared["ownerContact"] is None
    assert cleared["inUseSince"] is None

    events = eng.audit(f"{kind.removesuffix('s')}.edited")
    assert [e["detail"] for e in events] == [
        {
            "name": "General Ledger",
            "previousName": "Ledger",
            "fields": ["name", "origin"],
        },
        {
            "name": "General Ledger",
            "fields": ["ownerContact", "inUseSince", "inUseSinceApproximate"],
        },
    ]
    # A person's name stays out of a trail that outlives the engagement.
    assert "Pat Secret" not in json.dumps(
        _sql("SELECT detail FROM audit_events WHERE engagement_id = :e", e=eng.id)
    )


@LISTS
def test_an_edit_that_changes_nothing_writes_nothing(
    eng: Engagement, kind: str
) -> None:
    opened = eng.add("Ledger", kind, origin="built")
    before = _digest()
    assert eng.edit(opened, kind, name="Ledger", origin="built").json() == opened
    assert _digest() == before


@LISTS
def test_an_edit_of_an_older_version_is_refused(eng: Engagement, kind: str) -> None:
    opened = eng.add("Ledger", kind)
    assert eng.edit(opened, kind, origin="built").is_success
    before = _digest()
    late = eng.edit(opened, kind, origin="bought")
    assert late.status_code == 409, late.text
    assert f"changed this {kind.removesuffix('s')}" in late.json()["detail"]
    assert _digest() == before
    unstamped = eng.call("PATCH", eng.path(opened["id"], kind), {"origin": "bought"})
    assert unstamped.status_code == 422, unstamped.text


# --- Who may -------------------------------------------------------------------


@LISTS
def test_who_may_do_what(client: TestClient, kind: str) -> None:
    """Written by hand: the owner's answer of 2026-12-31, one line a case."""
    table = [
        # who, verb, on, answer
        (CONSULTANT, "GET", "list", 200),
        (SALES, "GET", "list", 200),
        (STRANGER, "GET", "list", 404),
        (CONSULTANT, "POST", "list", 200),
        (SALES, "POST", "list", 403),
        (STRANGER, "POST", "list", 404),
        (CONSULTANT, "PATCH", "one", 200),
        (SALES, "PATCH", "one", 403),
        (STRANGER, "PATCH", "one", 404),
        (CONSULTANT, "PATCH", "other", 404),
        (CONSULTANT, "PATCH", "gone", 404),
        (CONSULTANT, "DELETE", "one", 204),
        (SALES, "DELETE", "one", 403),
        (STRANGER, "DELETE", "one", 404),
        (CONSULTANT, "DELETE", "other", 404),
        (CONSULTANT, "DELETE", "gone", 404),
    ]
    for who, verb, on, expected in table:
        eng, neighbour = Engagement(client), Engagement(client)
        one, other = eng.add("Mine", kind), neighbour.add("Theirs", kind)
        path = {
            "one": eng.path(one["id"], kind),
            "other": eng.path(other["id"], kind),
            "gone": eng.path("app-000000000000", kind),
            "list": eng.path(kind=kind) if verb == "POST" else f"/inventory/{eng.id}",
        }[on]
        body = {
            "POST": {"name": "New"},
            "PATCH": {"name": "New", "expectedUpdatedAt": one["updatedAt"]},
        }.get(verb)
        before = _digest()
        answer = eng.call(verb, path, body, who)
        case = (who["X-OTS-User-Id"], verb, on)
        assert answer.status_code == expected, (case, answer.text)
        if verb == "GET" or expected >= 400:
            assert _digest() == before, case
        else:
            assert _digest() != before, case
        assert neighbour.listed()[kind] == [other], case
        if on in ("other", "gone"):
            said = f"This {kind.removesuffix('s')} was already removed."
            assert answer.json()["detail"] == said, case


def test_a_stakeholder_adds_only_through_a_step_of_their_own(eng: Engagement) -> None:
    before = _digest()
    for refused in (
        eng.tag("salesforce", step="Task_2", by=SALES),
        eng.tag(step="Task_2", by=SALES, newApplication={"name": "Mine"}),
    ):
        assert refused.status_code == 403, refused.text
    assert _digest() == before

    assert eng.tag("salesforce", by=SALES).is_success
    named = eng.tag("salesforce", by=SALES, newApplication={"name": "Quote Desk"})
    assert named.status_code == 200, named.text
    stored = eng.stored()
    assert {row["name"] for row in stored.values()} == {"Salesforce", "Quote Desk"}
    assert set(eng.tags()) == set(stored)
    assert [e["actor_id"] for e in eng.audit("application.added")] == ["inv-sales"] * 2


# --- Tagging a step ----------------------------------------------------------------


def test_picking_a_vendor_puts_it_in_the_inventory_once(eng: Engagement) -> None:
    assert eng.tag("sap-erp", "salesforce", "sap-erp").is_success
    assert eng.tag("salesforce", step="Task_2").is_success
    assert eng.tags() == ["sap-erp", "salesforce"]
    assert {i: r["name"] for i, r in eng.stored().items()} == {
        "sap-erp": "SAP S/4HANA",
        "salesforce": "Salesforce",
    }
    assert len(eng.audit("application.added")) == 2
    offered = {s["id"] for s in eng.listed()["suggestions"]}
    assert not offered & {"sap-erp", "salesforce", "custom"}
    # An older screen still sends it.
    assert eng.tag("custom").is_success


def test_a_new_application_joins_the_tags_that_are_there(eng: Engagement) -> None:
    assert eng.tag("salesforce").is_success
    # Without `systems`, what is on the step stays.
    answer = eng.call(
        "PATCH",
        f"/process/{eng.id}/{STREAM}/elements/Task_1",
        {"newApplication": {"name": "Policy Admin"}},
    )
    assert answer.status_code == 200, answer.text
    [own] = [i for i in eng.stored() if i != "salesforce"]
    assert eng.tags() == ["salesforce", own]
    assert answer.json()["elementMeta"]["Task_1"]["systems"] == ["salesforce", own]
    # The workshop replaces the main one, which is the first.
    assert eng.tag(own, newApplication={"name": "Main", "primary": True}).is_success
    assert [eng.stored()[i]["name"] for i in eng.tags()] == ["Main", "Policy Admin"]


def test_a_tag_must_name_something(client: TestClient, eng: Engagement) -> None:
    theirs = Engagement(client).add("Theirs")
    before = _digest()
    for wrong in ("no-such-thing", "", " ", theirs["id"], "SALESFORCE"):
        # Beside one that is fine: nothing of it may be stored either.
        answer = eng.tag("workday", wrong)
        assert answer.status_code == 422, (wrong, answer.text)
        assert "An application you chose is no longer" in answer.json()["detail"]
    for name in ("", " ", "x" * 121, "a\x00b"):
        assert eng.tag(newApplication={"name": name}).status_code == 422, ascii(name)
    assert _digest() == before


def test_the_audit_trail_names_what_a_step_runs_on(eng: Engagement) -> None:
    own = eng.add("Policy Admin")
    assert eng.tag(own["id"], "salesforce").is_success
    detail = eng.audit("process.element_tagged")[-1]["detail"]
    assert detail["applications"] == ["Policy Admin", "Salesforce"]


# --- Removing ------------------------------------------------------------------------


def test_what_is_in_use_stays_and_the_answer_says_where(eng: Engagement) -> None:
    own = eng.add("Policy Admin")
    assert eng.tag(own["id"]).is_success
    assert eng.tag(own["id"], step="Task_2", stream="p2p").is_success
    # A process that is switched off can be switched on again.
    _write(
        "UPDATE engagements SET value_streams_config = CAST(:c AS jsonb) WHERE id = :e",
        c=json.dumps(
            [
                {"type": STREAM, "label": "Order to Cash", "enabled": True},
                {"type": "p2p", "label": "Buying", "enabled": False},
            ]
        ),
        e=eng.id,
    )
    before = _digest()
    refused = eng.call("DELETE", eng.path(own["id"]))
    assert refused.status_code == 409, refused.text
    said = refused.json()["detail"]
    assert "“Policy Admin” is in use" in said
    assert "Order to Cash: “Capture order”" in said
    assert "Buying: “Approve & bill”" in said
    assert _digest() == before

    assert eng.tag().is_success
    assert eng.call("DELETE", eng.path(own["id"])).status_code == 409
    assert eng.tag(step="Task_2", stream="p2p").is_success
    assert eng.call("DELETE", eng.path(own["id"])).status_code == 204
    assert eng.stored() == {}
    [event] = eng.audit("application.removed")
    assert event["artefact_id"] == own["id"]
    assert event["detail"] == {"name": "Policy Admin"}


def test_a_step_that_is_gone_does_not_hold_an_application(eng: Engagement) -> None:
    own = eng.add("Policy Admin")
    assert eng.tag(own["id"], step="Task_2").is_success
    _write(
        "UPDATE process_states SET bpmn_xml = :x WHERE engagement_id = :e",
        x=_xml("Task_1"),
        e=eng.id,
    )
    assert eng.call("DELETE", eng.path(own["id"])).status_code == 204
    # Undo brings the step back, and its tag can still be read and taken off.
    _write(
        "UPDATE process_states SET bpmn_xml = :x WHERE engagement_id = :e",
        x=_xml("Task_1", "Task_2"),
        e=eng.id,
    )
    assert _reality(eng)["Task_2"] == ["Removed application"]
    assert eng.tag(own["id"], "salesforce", step="Task_2").is_success
    assert eng.tag("salesforce", step="Task_2").is_success
    assert eng.tag(own["id"], step="Task_2").status_code == 422


def test_a_removed_vendor_typed_again_is_on_the_step_once(eng: Engagement) -> None:
    """Its tag came back with the step, and the name gives the same id."""
    assert eng.tag("salesforce").is_success
    _write("DELETE FROM applications WHERE engagement_id = :e", e=eng.id)
    typed = eng.tag("salesforce", newApplication={"name": "Salesforce"})
    assert typed.status_code == 200, typed.text
    assert eng.tags() == ["salesforce"]


def test_a_step_of_another_type_holds_an_application(eng: Engagement) -> None:
    """The map's own menu turns a task into a user task. It is still a step."""
    own = eng.add("Policy Admin")
    assert eng.tag(own["id"]).is_success
    _write(
        "UPDATE process_states SET bpmn_xml = :x WHERE engagement_id = :e",
        x=_xml("Task_1").replace("bpmn:task", "bpmn:userTask"),
        e=eng.id,
    )
    refused = eng.call("DELETE", eng.path(own["id"]))
    assert refused.status_code == 409, refused.text
    assert "“Capture order”" in refused.json()["detail"]


def test_an_application_from_an_odd_old_tag_can_be_edited_and_removed(
    eng: Engagement,
) -> None:
    """Its id is the tag, and a tag could be any text."""
    odd = "CRM/ERP mix?"
    _write(
        "INSERT INTO applications VALUES (:e, :i, 'Mix', NULL, NULL, NULL, NULL, "
        "false, 'then', 'then')",
        e=eng.id,
        i=odd,
    )
    [app] = eng.listed()["applications"]
    path = eng.path(quote(odd, safe=""))
    changed = eng.call("PATCH", path, {"name": "CRM", "expectedUpdatedAt": "then"})
    assert changed.status_code == 200, changed.text
    assert (app["id"], changed.json()["id"]) == (odd, odd)
    assert eng.call("DELETE", path).status_code == 204
    assert eng.stored() == {}


def test_a_long_list_of_uses_is_cut(eng: Engagement) -> None:
    own = eng.add("Policy Admin")
    steps = {f"S{n}": f"Step {n}" for n in range(1, 9)}
    xml = "".join(f'<bpmn:task id="{i}" name="{name}" />' for i, name in steps.items())
    _write(
        "UPDATE process_states SET bpmn_xml = :x, element_meta = CAST(:m AS jsonb) "
        "WHERE engagement_id = :e AND stream_type = :s",
        x=xml,
        m=json.dumps({i: {"systems": [own["id"]]} for i in steps}),
        e=eng.id,
        s=STREAM,
    )
    said = eng.call("DELETE", eng.path(own["id"])).json()["detail"]
    assert "“Step 5” and 3 more." in said
    assert "Step 6" not in said


@pytest.mark.parametrize("status", ["draft", "accepted", "dismissed"])
def test_an_initiative_holds_an_application(eng: Engagement, status: str) -> None:
    item = eng.decide(eng.initiative("Ledger", "changes"), status)
    [app_id] = eng.stored()
    before = _digest()
    refused = eng.call("DELETE", eng.path(app_id))
    assert refused.status_code == 409, refused.text
    said = f"“Ledger” is in use. Initiatives: “Claims desk” ({status}). "
    said += "Take it off these initiatives first."
    if status != "draft":
        said += " An accepted or dismissed initiative must go back to draft first."
    assert refused.json()["detail"] == said
    assert _digest() == before

    back = eng.decide(item, "draft")
    body = {"expectedUpdatedAt": back["updatedAt"], "applications": []}
    eng.ok("PATCH", eng.initiatives(item["id"]), body)
    assert eng.call("DELETE", eng.path(app_id)).status_code == 204


def test_steps_and_initiatives_are_listed_together(eng: Engagement) -> None:
    for n in range(1, 8):
        # The last one is accepted, and is not among the five that are shown.
        made = eng.initiative("Salesforce", "replaces", f"Idea {n}")
        eng.decide(made, "accepted" if n == 7 else "draft")
    # Neither of these holds it: another application, and the same vendor in
    # another engagement, where it has the same id.
    eng.initiative("Other", "replaces", "Elsewhere")
    Engagement(eng.client).initiative("Salesforce", "replaces", "Theirs")
    assert eng.tag("salesforce").is_success
    said = eng.call("DELETE", eng.path("salesforce")).json()["detail"]
    assert said == (
        "“Salesforce” is in use. Order to Cash: “Capture order”. "
        "Initiatives: “Idea 1” (draft), “Idea 2” (draft), “Idea 3” (draft), "
        "“Idea 4” (draft), “Idea 5” (draft) and 2 more. "
        "Take it off these steps and initiatives first. "
        "An accepted or dismissed initiative must go back to draft first."
    )


def test_a_removed_vendor_is_a_suggestion_again(eng: Engagement) -> None:
    assert eng.tag("salesforce").is_success
    assert eng.tag().is_success
    assert eng.call("DELETE", eng.path("salesforce")).status_code == 204
    assert "salesforce" in {s["id"] for s in eng.listed()["suggestions"]}
    assert eng.tag("salesforce").is_success


# --- What an application runs on -----------------------------------------------------


def test_an_application_runs_on_any_number_of_platforms(eng: Engagement) -> None:
    made = [eng.add(name, "platforms")["id"] for name in ("VMware", "AWS", "z/OS")]
    some = sorted(made[:2])
    # Twice, and in the wrong order: it is the same thing said again.
    own = eng.add("Ledger", platformIds=[some[1], some[0], some[1]])
    assert own["platformIds"] == some == eng.stored()[own["id"]]["platform_ids"]
    assert eng.add("Bare")["platformIds"] == []
    before = _digest()
    same = eng.edit(own, platformIds=[some[1], some[0]])
    assert same.json() == own
    assert _digest() == before

    # What was not sent stays, as for every other fact.
    renamed = eng.edit(own, name="Books").json()
    assert renamed["platformIds"] == some
    moved = eng.edit(renamed, platformIds=[made[2]]).json()
    assert moved["platformIds"] == [made[2]]
    assert eng.audit("application.edited")[-1]["detail"] == {
        "name": "Books",
        "fields": ["platformIds"],
    }
    assert eng.edit(moved, platformIds=[]).json()["platformIds"] == []
    assert _on_a_platform_that_is_not_there(eng.id) == []


def test_an_application_runs_on_a_platform_of_this_client(
    client: TestClient, eng: Engagement
) -> None:
    here = eng.add("AWS", "platforms")["id"]
    own = eng.add("Ledger")
    theirs = Engagement(client).add("Azure", "platforms")["id"]
    before = _digest()
    for wrong in (theirs, own["id"], "plat-000000000000", "salesforce", "", "a\x00b"):
        # Beside one that is fine: nothing of it may be stored either.
        facts = {"platformIds": [here, wrong]}
        for answer in (
            eng.call("POST", eng.path(), {"name": "New", **facts}),
            eng.edit(own, **facts),
        ):
            assert answer.status_code == 422, (ascii(wrong), answer.text)
            assert "A platform you chose is no longer" in answer.json()["detail"]
    # Empty by an empty list only, so nothing else can be taken for it.
    assert eng.edit(own, platformIds=None).status_code == 422
    # A platform runs on nothing.
    on_one = {"name": "New", "platformIds": [here]}
    assert eng.call("POST", eng.path(kind="platforms"), on_one).status_code == 422
    assert _digest() == before


def test_a_platform_that_an_application_runs_on_stays(eng: Engagement) -> None:
    aws = eng.add("AWS", "platforms")
    for n in range(1, 8):
        eng.add(f"App {n}", platformIds=[aws["id"]])
    eng.add("Elsewhere", platformIds=[eng.add("Azure", "platforms")["id"]])
    before = _digest()
    refused = eng.call("DELETE", eng.path(aws["id"], "platforms"))
    assert refused.status_code == 409, refused.text
    assert refused.json()["detail"] == (
        "“AWS” is in use. Applications: “App 1”, “App 2”, “App 3”, “App 4”, "
        "“App 5” and 2 more. Untick it under “Runs on” in these applications first."
    )
    assert _digest() == before


def test_a_platform_that_nothing_runs_on_can_go(
    client: TestClient, eng: Engagement
) -> None:
    aws = eng.add("AWS", "platforms")
    first, second = (
        eng.add(name, platformIds=[aws["id"]]) for name in ("Ledger", "CRM")
    )
    # The same id in another engagement: only this one's applications count.
    neighbour = Engagement(client)
    neighbour.add("Theirs")
    _write(
        "UPDATE applications SET platform_ids = CAST(:p AS jsonb) "
        "WHERE engagement_id = :e",
        p=json.dumps([aws["id"]]),
        e=neighbour.id,
    )
    assert eng.edit(first, platformIds=[]).is_success
    assert eng.call("DELETE", eng.path(aws["id"], "platforms")).status_code == 409
    # Removing an application frees its platforms.
    assert eng.call("DELETE", eng.path(second["id"])).status_code == 204
    assert eng.call("DELETE", eng.path(aws["id"], "platforms")).status_code == 204
    assert eng.stored("platforms") == {}
    [event] = eng.audit("platform.removed")
    assert (event["artefact_type"], event["artefact_id"]) == ("platform", aws["id"])
    assert event["detail"] == {"name": "AWS"}


# --- At the same moment ----------------------------------------------------------------


def _holding_a_tag(eng: Engagement, app_id: str) -> Callable[[Session], None]:
    """Someone is putting this on Task_2, as the route does it."""

    def first(session: Session) -> None:
        where = {"e": eng.id, "s": STREAM}
        session.execute(
            text(
                "SELECT 1 FROM process_states WHERE engagement_id = :e "
                "AND stream_type = :s FOR UPDATE"
            ),
            where,
        )
        session.execute(
            text(
                "SELECT 1 FROM applications WHERE engagement_id = :e "
                "AND id = :a FOR KEY SHARE"
            ),
            {"e": eng.id, "a": app_id},
        )
        session.execute(
            text(
                "UPDATE process_states SET element_meta = element_meta || "
                "CAST(:m AS jsonb) WHERE engagement_id = :e AND stream_type = :s"
            ),
            {**where, "m": json.dumps({"Task_2": {"systems": [app_id]}})},
        )

    return first


def _connector_ready(eng: Engagement, monkeypatch: pytest.MonkeyPatch) -> dict:
    """An extract that is ready to import into Task_1; the body that does it."""
    import connectors_router
    import evidence_contract

    with Session(db.engine) as session:
        connectors_router._ensure_state(session, eng.id)
    _write(
        "UPDATE connector_connections SET connected = true WHERE engagement_id = :e",
        e=eng.id,
    )
    _write("DELETE FROM connector_field_mappings WHERE engagement_id = :e", e=eng.id)
    with Session(db.engine) as session:
        session.add(
            db_models.ConnectorMappingRow(
                id=f"map-{uuid.uuid4().hex[:8]}",
                engagement_id=eng.id,
                connector_type="salesforce",
                source_field="Opportunity.StageName",
                target_field="Task_1",
                target_type="bpmn_task",
                target_label="Capture order",
                stream_type=STREAM,
            )
        )
        session.commit()
    api = SimpleNamespace(router=connectors_router, contract=evidence_contract)
    _use_extractor(api, monkeypatch, "Won")
    preview = eng.ok(
        "POST", f"/connectors/{eng.id}/salesforce/preview", {"streamType": STREAM}
    )
    return {"streamType": STREAM, "snapshotId": preview["snapshotId"]}


@pytest.mark.parametrize("writer", ["tag", "ai tags", "ai map edit", "connector"])
def test_two_writes_to_the_tags_both_stay(
    eng: Engagement, monkeypatch: pytest.MonkeyPatch, writer: str
) -> None:
    own = eng.add("Policy Admin")
    if writer == "tag":
        call = lambda: eng.tag("salesforce")  # noqa: E731
        kept = lambda entry: entry["systems"] == ["salesforce"]  # noqa: E731
    elif writer == "ai tags":
        _write(
            "UPDATE process_states SET element_meta = '{}' WHERE engagement_id = :e",
            e=eng.id,
        )
        _answers(
            monkeypatch,
            {
                "suggestions": [
                    {"taskId": "Task_1", "functionUnit": "it", "systems": []}
                ]
            },
        )
        call = lambda: eng.call(  # noqa: E731
            "POST", f"/agents/{eng.id}/{STREAM}/draft-process-tags"
        )
        kept = lambda entry: entry["aiSuggestion"]["functionUnit"] == "it"  # noqa: E731
    elif writer == "ai map edit":
        _write(
            "UPDATE process_states SET bpmn_xml = :x WHERE engagement_id = :e",
            x=bpmn_edit.render_linear_bpmn_xml(
                STREAM, [(i, NAMES[i], "sales") for i in ("Task_1", "Task_2")]
            ),
            e=eng.id,
        )
        call = lambda: eng.call(  # noqa: E731
            "POST",
            f"/agents/{eng.id}/{STREAM}/apply-bpmn-edit",
            {"op": "remove", "taskId": "Task_1", "rationale": "r"},
        )
        kept = lambda entry: entry is None  # noqa: E731
    else:
        body = _connector_ready(eng, monkeypatch)
        call = lambda: eng.call(  # noqa: E731
            "POST", f"/connectors/{eng.id}/salesforce/apply", body
        )
        kept = lambda entry: "Won" in json.dumps(entry)  # noqa: E731

    answer = _second_visit(_holding_a_tag(eng, own["id"]), call)
    assert answer.status_code == 200, answer.text
    assert eng.tags("Task_2") == [own["id"]], "the first one's tag is lost"
    assert kept(eng.meta().get("Task_1")), eng.meta()
    assert _tags_without_an_application(eng.id) == []


def test_the_locked_row_is_the_one_stored_now(eng: Engagement) -> None:
    """Also for a caller that read the row before, and still holds it."""
    with Session(db.engine) as session:
        early = session.get(db_models.ProcessStateRow, (eng.id, STREAM))
        assert eng.tag("salesforce").is_success
        locked = process_router.locked_state(session, eng.id, STREAM)
        assert locked is early
        assert locked.element_meta["Task_1"]["systems"] == ["salesforce"]


def test_a_tag_that_is_first_stops_the_removal(eng: Engagement) -> None:
    own = eng.add("Policy Admin")
    answer = _second_visit(
        _holding_a_tag(eng, own["id"]),
        lambda: eng.call("DELETE", eng.path(own["id"])),
    )
    assert answer.status_code == 409, answer.text
    assert _tags_without_an_application(eng.id) == []


@pytest.mark.parametrize("app_id", ["own", "salesforce"])
def test_a_removal_that_is_first_stops_the_tag(eng: Engagement, app_id: str) -> None:
    if app_id == "own":
        app_id = eng.add("Policy Admin")["id"]
    else:
        eng.add("Salesforce")

    def removing(session: Session) -> None:
        named = {"e": eng.id, "a": app_id}
        where = "FROM applications WHERE engagement_id = :e AND id = :a"
        session.execute(text(f"SELECT 1 {where} FOR UPDATE"), named)
        session.execute(text(f"DELETE {where}"), named)

    answer = _second_visit(removing, lambda: eng.tag(app_id))
    if app_id == "salesforce":
        # A vendor can be picked again at any time.
        assert answer.status_code == 200, answer.text
        assert set(eng.stored()) == {"salesforce"}
    else:
        assert answer.status_code == 422, answer.text
        assert eng.tags() == []
    assert _tags_without_an_application(eng.id) == []


@pytest.mark.parametrize("status", ["new", "draft"])
def test_an_initiative_that_is_first_stops_the_removal(
    eng: Engagement, status: str
) -> None:
    own = eng.add("Policy Admin")
    draft = None if status == "new" else eng.initiative("Other", "changes")

    def naming(session: Session) -> None:
        """As the route does it, by hand."""
        named = {"e": eng.id, "a": own["id"]}
        session.execute(
            text(
                "SELECT 1 FROM applications WHERE engagement_id = :e "
                "AND id = :a FOR KEY SHARE"
            ),
            named,
        )
        listed = json.dumps([{"applicationId": own["id"], "effect": "changes"}])
        if draft:
            statement = "UPDATE initiatives SET applications = CAST(:l AS jsonb) "
            statement += "WHERE id = :i"
        else:
            statement = (
                "INSERT INTO initiatives (id, engagement_id, name, narrative, "
                "horizon, status, source, created_at, updated_at, applications) "
                "VALUES (:i, :e, 'New', '', 'next', 'draft', 'manual', '1', '1', "
                "CAST(:l AS jsonb))"
            )
        row_id = draft["id"] if draft else f"init-{uuid.uuid4().hex[:12]}"
        values = {"l": listed, "i": row_id} | ({} if draft else {"e": eng.id})
        session.execute(text(statement), values)

    answer = _second_visit(naming, lambda: eng.call("DELETE", eng.path(own["id"])))
    assert answer.status_code == 409, answer.text
    assert _named_without_an_application(eng.id) == []


@pytest.mark.parametrize("status", ["new", "draft"])
@pytest.mark.parametrize("app_id", ["own", "salesforce"])
def test_a_removal_that_is_first_stops_the_initiative(
    eng: Engagement, app_id: str, status: str
) -> None:
    if app_id == "own":
        app_id = eng.add("Policy Admin")["id"]
    else:
        eng.add("Salesforce")
    draft = None if status == "new" else eng.initiative("Other", "changes")
    body: dict = {"applications": [{"applicationId": app_id, "effect": "replaces"}]}

    def removing(session: Session) -> None:
        named = {"e": eng.id, "a": app_id}
        where = "FROM applications WHERE engagement_id = :e AND id = :a"
        session.execute(text(f"SELECT 1 {where} FOR UPDATE"), named)
        session.execute(text(f"DELETE {where}"), named)

    def writing() -> httpx.Response:
        if draft:
            stamp = {"expectedUpdatedAt": draft["updatedAt"]}
            return eng.call("PATCH", eng.initiatives(draft["id"]), {**body, **stamp})
        new = {"name": "New", "streams": [STREAM], **body}
        return eng.call("POST", eng.initiatives(), new)

    answer = _second_visit(removing, writing)
    # A vendor can be picked again at any time.
    expected = 200 if app_id == "salesforce" else 422
    assert answer.status_code == expected, answer.text
    assert _named_without_an_application(eng.id) == []


def _naming_a_platform(eng: Engagement, app_id: str, platform_id: str):
    """Someone is ticking this platform, as the route does it."""

    def first(session: Session) -> None:
        named = {"e": eng.id, "a": app_id, "p": platform_id}
        for statement in (
            "SELECT 1 FROM applications WHERE engagement_id = :e AND id = :a "
            "FOR NO KEY UPDATE",
            "SELECT 1 FROM platforms WHERE engagement_id = :e AND id = :p "
            "FOR KEY SHARE",
            "UPDATE applications SET platform_ids = jsonb_build_array(CAST(:p AS text)) "
            "WHERE engagement_id = :e AND id = :a",
        ):
            values = {k: v for k, v in named.items() if f":{k}" in statement}
            session.execute(text(statement), values)

    return first


def test_an_application_that_is_first_stops_the_platforms_removal(
    eng: Engagement,
) -> None:
    own, aws = eng.add("Ledger"), eng.add("AWS", "platforms")
    answer = _second_visit(
        _naming_a_platform(eng, own["id"], aws["id"]),
        lambda: eng.call("DELETE", eng.path(aws["id"], "platforms")),
    )
    assert answer.status_code == 409, answer.text
    assert eng.stored()[own["id"]]["platform_ids"] == [aws["id"]]
    assert _on_a_platform_that_is_not_there(eng.id) == []


@pytest.mark.parametrize("verb", ["POST", "PATCH"])
def test_a_platforms_removal_that_is_first_stops_the_application(
    eng: Engagement, verb: str
) -> None:
    own, aws = eng.add("Ledger"), eng.add("AWS", "platforms")

    def removing(session: Session) -> None:
        named = {"e": eng.id, "p": aws["id"]}
        where = "FROM platforms WHERE engagement_id = :e AND id = :p"
        session.execute(text(f"SELECT 1 {where} FOR UPDATE"), named)
        session.execute(text(f"DELETE {where}"), named)

    def writing() -> httpx.Response:
        facts = {"platformIds": [aws["id"]]}
        if verb == "PATCH":
            return eng.edit(own, **facts)
        return eng.call("POST", eng.path(), {"name": "New", **facts})

    answer = _second_visit(removing, writing)
    assert answer.status_code == 422, answer.text
    assert set(eng.stored()) == {own["id"]}
    assert _on_a_platform_that_is_not_there(eng.id) == []


# --- Names, not ids ---------------------------------------------------------------------

MARKUP = "Ledger <b>& Co"
RENAMED = "Books <i>& Sons"


def _answers(monkeypatch: pytest.MonkeyPatch, payload: dict | None) -> list[str]:
    """Replaces the model. Returns the list each prompt is put in.

    The routers are looked up here, not at the top of the file: other files load
    the API again, and the app then runs the new copies.
    """
    import agents_router
    import gaps_router

    prompts: list[str] = []

    def replace(router: ModuleType) -> None:
        async def answer(system: str, user: str, schema: dict, **_: object):
            prompts.append(f"{system}\n{user}\n{json.dumps(schema)}")
            if payload is None:
                raise router.LlmUnavailable("down")
            return payload, "stub"

        monkeypatch.setattr(router, "generate_json", answer)

    replace(agents_router)
    replace(gaps_router)
    return prompts


def _reality(eng: Engagement) -> dict[str, list[str]]:
    report = eng.ok("GET", f"/reality/{eng.id}/{STREAM}")
    return {step["id"]: step["systems"] for step in report["reality"]}


def _pdf(eng: Engagement, monkeypatch: pytest.MonkeyPatch) -> str:
    import export_router

    texts: list[str] = []
    paragraph = export_router.Paragraph

    def spy(content: str, style: object):
        texts.append(content)
        return paragraph(content, style)

    with monkeypatch.context() as patch:
        patch.setattr(export_router, "Paragraph", spy)
        answer = eng.call("GET", f"/engagements/{eng.id}/export.pdf")
    assert answer.status_code == 200, answer.text
    assert answer.content.startswith(b"%PDF-")
    return "\n".join(texts)


def test_every_reader_says_the_name_it_has_now(
    eng: Engagement, monkeypatch: pytest.MonkeyPatch
) -> None:
    import alignment_router

    own = eng.add(MARKUP, ownerContact="Pat Secret")
    assert eng.tag(own["id"], "sap-erp").is_success
    rows = eng.ok("GET", f"/teleology/{eng.id}")["rows"]
    row_id = next(r["id"] for r in rows if r["streamType"] == STREAM)
    eng.ok("PATCH", f"/teleology/{eng.id}/rows/{row_id}", {"goals": ["Faster"]})

    def everywhere() -> dict[str, str]:
        found = {
            "reality": json.dumps(_reality(eng), ensure_ascii=False),
            # What Reality takes its scores from.
            "one stream": asyncio.run(
                alignment_router.build_alignment_stream_slice(eng.id, STREAM)
            ).model_dump_json(),
            "alignment": json.dumps(
                eng.ok("GET", f"/alignment/{eng.id}"), ensure_ascii=False
            ),
            "pdf": _pdf(eng, monkeypatch),
        }
        prompts = _answers(monkeypatch, None)
        for path in (
            f"/agents/{eng.id}/{STREAM}/draft-teleology",
            f"/agents/{eng.id}/{STREAM}/bridge-gaps",
            f"/agents/{eng.id}/{STREAM}/draft-bpmn-edits",
            f"/agents/{eng.id}/draft-initiatives",
            f"/gaps/{eng.id}/{STREAM}/analyze",
        ):
            asked = len(prompts)
            eng.call("POST", path)
            assert len(prompts) == asked + 1, path
            found[path.rsplit("/", 1)[1]] = prompts[-1]
        return found

    for name in (MARKUP, RENAMED):
        for where, said in everywhere().items():
            shown = name if where != "pdf" else name.replace("&", "&amp;")
            shown = shown if where != "pdf" else shown.replace("<", "&lt;")
            shown = shown if where != "pdf" else shown.replace(">", "&gt;")
            assert shown in said, where
            assert "SAP S/4HANA" in said, where
            assert own["id"] not in said, where
            assert "sap-erp" not in said, where
            assert "Pat Secret" not in said, where
        eng.ok(
            "PATCH",
            eng.path(own["id"]),
            {
                "name": RENAMED,
                "expectedUpdatedAt": eng.listed()["applications"][0]["updatedAt"],
            },
        )


def test_the_model_chooses_from_this_clients_applications(
    eng: Engagement, monkeypatch: pytest.MonkeyPatch
) -> None:
    own = eng.add("Policy Admin", ownerContact="Pat Secret")
    assert eng.tag("salesforce").is_success
    prompts = _answers(
        monkeypatch,
        {
            "suggestions": [
                {
                    "taskId": "Task_2",
                    "functionUnit": "finance",
                    "systems": ["made-up", own["id"], "workday", "netsuite"],
                    "rationale": "r",
                }
            ]
        },
    )
    drafted = eng.ok("POST", f"/agents/{eng.id}/{STREAM}/draft-process-tags")
    [proposal] = drafted["suggestions"]
    assert proposal["systems"] == [own["id"], "workday"]
    [prompt] = prompts
    assert f"{own['id']} · Policy Admin" in prompt
    assert "workday · Workday" in prompt
    assert "custom · " not in prompt
    assert "Pat Secret" not in prompt
    schema = json.loads(prompt.splitlines()[-1])
    choices = schema["properties"]["suggestions"]["items"]["properties"]["systems"]
    assert set(choices["items"]["enum"]) == {own["id"], *VENDORS} - {"custom"}
    # A proposal is not a use: nothing is added until a person accepts it.
    assert set(eng.stored()) == {own["id"], "salesforce"}
    assert eng.call("DELETE", eng.path(own["id"])).status_code == 204


# --- What hangs together -----------------------------------------------------------------


@LISTS
def test_a_function_that_owns_something_cannot_go(eng: Engagement, kind: str) -> None:
    eng.add("Ledger", kind, ownerFunction="finance")
    functions = eng.ok("GET", f"/engagements/{eng.id}")["enterpriseFunctions"]
    counted = {fn["id"]: fn["usageCount"] for fn in functions}
    assert counted["finance"] == 1
    assert counted["it"] == 0


def test_a_deleted_engagement_leaves_only_its_audit_trail(eng: Engagement) -> None:
    neighbour = Engagement(eng.client)
    neighbour.add("Theirs", platformIds=[neighbour.add("AWS", "platforms")["id"]])
    eng.add("By hand", platformIds=[eng.add("AWS", "platforms")["id"]])
    assert eng.tag("salesforce").is_success
    eng.initiative("By hand", "replaces")
    named = [
        row["table_name"]
        for row in _sql(
            "SELECT table_name FROM information_schema.columns "
            "WHERE table_schema = 'public' AND column_name = 'engagement_id'"
        )
    ]
    assert {"applications", "platforms"} < set(named) and len(named) > 10

    def left(engagement_id: str) -> dict[str, int]:
        counts = {
            table: _sql(
                f'SELECT count(*) AS n FROM "{table}" WHERE engagement_id = :e',
                e=engagement_id,
            )[0]["n"]
            for table in named
        }
        return {table: n for table, n in counts.items() if n}

    assert left(eng.id)["applications"] == 2
    assert left(eng.id)["platforms"] == 1
    assert left(eng.id)["initiatives"] == 1
    others = left(neighbour.id)
    assert eng.call("DELETE", f"/engagements/{eng.id}").status_code == 204
    assert set(left(eng.id)) == {"audit_events"}
    assert left(neighbour.id) == others
