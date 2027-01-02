"""PB-109 slice A: seven business values, and the client's own purpose.

The seven are typed here by hand, and what was stored is read with SQL, so a
check shares no code with what it checks.
"""

from __future__ import annotations

import json
import random
from collections.abc import Callable, Iterator

import httpx
import pytest
import sqlalchemy as sa
from alembic import command
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlmodel import Session

import db
from test_first_visit_race import _second_visit
from test_handoff import Engagement as HandoffEngagement
from test_inventory import (
    CONSULTANT,
    SALES,
    STRANGER,
    Engagement,
    _digest,
    _headers,
    _sql,
)

LABELS = {
    "revenue": "Revenue",
    "cost": "Cost",
    "cx": "Customer experience",
    "ttm": "Time to market",
    "ix": "Internal - Experience",  # the owner's words, 2027-01-02
    "risk": "Enterprise risk management",
    "brand": "Brand enhancement",
}
FIRST_FOUR = ["revenue", "cost", "cx", "ttm"]
NOTHING = {value: [] for value in LABELS}
BEFORE, THIS = "y190a9b0c1d2", "z200b0c1d2e3"
STREAM = "o2c"

EACH_AND_ALL = pytest.mark.parametrize(
    "named", [*([v] for v in LABELS), list(LABELS)], ids=lambda named: "+".join(named)
)


@pytest.fixture(scope="module")
def client() -> Iterator[TestClient]:
    from main import app

    yield TestClient(app, raise_server_exceptions=False)


@pytest.fixture
def eng(client: TestClient) -> Engagement:
    return Engagement(client)


# --- One list, everywhere ------------------------------------------------------


def test_the_seven_values_are_the_owners() -> None:
    import org_themes

    assert {v.id: v.label for v in org_themes.BUSINESS_VALUES} == LABELS
    assert list(org_themes.ORG_THEMES) == list(LABELS)
    internal = [v.id for v in org_themes.BUSINESS_VALUES if v.internal]
    assert internal == ["ix", "risk", "brand"]


def _goal_row(eng: Engagement) -> dict:
    rows = eng.ok("GET", f"/teleology/{eng.id}")["rows"]
    return next(r for r in rows if r["streamType"] == STREAM and not r["functionUnit"])


def _gap_analysis(eng: Engagement) -> dict:
    streams = eng.ok("GET", f"/alignment/{eng.id}")["streams"]
    return next(s for s in streams if s["streamType"] == STREAM)


@EACH_AND_ALL
def test_a_goal_can_name_it(eng: Engagement, named: list[str]) -> None:
    row = _goal_row(eng)
    assert row["orgAmbitions"] == NOTHING
    said = {value: [f"Better {value}"] for value in named}
    path = f"/teleology/{eng.id}/rows/{row['id']}"
    answer = eng.ok("PATCH", path, {"orgAmbitions": said})
    assert answer["orgAmbitions"] == {**NOTHING, **said}
    [stored] = _sql(
        "SELECT org_ambitions AS a FROM teleology_rows WHERE id = :i", i=row["id"]
    )
    assert {v: lines for v, lines in stored["a"].items() if lines} == said
    # Gap Analysis reads the same row.
    stream = _gap_analysis(eng)
    assert stream["units"][0]["orgAmbitions"] == {**NOTHING, **said}


@EACH_AND_ALL
def test_an_initiative_can_name_it(eng: Engagement, named: list[str]) -> None:
    said = {value: f"Better {value}" for value in named}
    body = {"name": "Post-quantum", "streams": [STREAM], "orgImpact": said}
    made = eng.ok("POST", eng.initiatives(), body)
    assert made["orgImpact"] == said
    again = {value: f"Much better {value}" for value in named}
    stamp = {"expectedUpdatedAt": made["updatedAt"]}
    path = eng.initiatives(made["id"])
    assert eng.ok("PATCH", path, {**stamp, "orgImpact": again})["orgImpact"] == again
    [stored] = _sql(
        "SELECT org_impact AS i FROM initiatives WHERE id = :i", i=made["id"]
    )
    assert stored["i"] == again


def test_an_initiative_cannot_name_an_eighth(eng: Engagement) -> None:
    made = eng.ok("POST", eng.initiatives(), {"name": "One", "streams": [STREAM]})
    before = _digest()
    wrong = {"orgImpact": {"speed": "Faster"}}
    stamp = {"expectedUpdatedAt": made["updatedAt"]}
    for answer in (
        eng.call(
            "POST", eng.initiatives(), {"name": "Two", "streams": [STREAM], **wrong}
        ),
        eng.call("PATCH", eng.initiatives(made["id"]), {**stamp, **wrong}),
    ):
        assert answer.status_code == 422, answer.text
    assert _digest() == before


def test_an_initiative_that_names_none_is_saved_and_accepted(eng: Engagement) -> None:
    """The reminder is on the screen only: it never blocks."""
    made = eng.ok("POST", eng.initiatives(), {"name": "One", "streams": [STREAM]})
    assert made["orgImpact"] == {}
    assert eng.decide(made, "accepted")["status"] == "accepted"


# --- What the AI is asked, and what it may answer --------------------------------


def _asked_for(schema: dict, array: str, field: str) -> dict:
    return schema["properties"][array]["items"]["properties"][field]


def test_the_ai_is_asked_for_all_seven_in_words_it_can_read() -> None:
    import agents_router
    import org_themes

    goals = _asked_for(agents_router.DRAFT_SCHEMA, "rows", "orgAmbitions")
    initiatives = _asked_for(
        agents_router.INITIATIVES_SCHEMA, "initiatives", "orgImpact"
    )
    for schema in (goals, initiatives):
        assert list(schema["properties"]) == list(LABELS)
        assert schema["required"] == list(LABELS)
        assert schema["additionalProperties"] is False
    meaning = {v.id: v.description for v in org_themes.BUSINESS_VALUES}
    assert "own people" in meaning["ix"] and "not their customers" in meaning["ix"]
    for prompt in (
        agents_router.SYSTEM_PROMPT,
        agents_router.INITIATIVES_SYSTEM_PROMPT,
    ):
        for value, label in LABELS.items():
            assert f"- {value} ({label}): {meaning[value]}" in prompt, value
    # Or it would make something up for each of the seven.
    assert "the evidence says nothing about gets an empty list" in (
        agents_router.SYSTEM_PROMPT
    )


def test_a_drafted_goal_or_initiative_keeps_the_seven_and_drops_an_eighth() -> None:
    from db_models import TeleologyRowDB
    from initiative_draft import normalize_initiative_item
    from teleology_router import add_draft

    row = TeleologyRowDB(
        id="t", engagement_id="e", stream_type=STREAM, org_ambitions={}, updated_at="1"
    )
    said = {value: [f"Better {value}"] for value in LABELS}
    add_draft(row, {"orgAmbitions": {**said, "speed": ["Faster"]}})
    assert row.org_ambitions == said

    one_each = {value: f" Better {value} " for value in LABELS}
    drafted = normalize_initiative_item(
        {
            "name": "A",
            "streams": ["o2c", "p2p"],
            "orgImpact": {**one_each, "speed": "x"},
        },
        {"o2c", "p2p"},
    )
    assert drafted["orgImpact"] == {value: f"Better {value}" for value in LABELS}
    empty = normalize_initiative_item(
        {"streams": ["o2c", "p2p"], "orgImpact": {"ix": None, "risk": "  "}},
        {"o2c", "p2p"},
    )
    assert empty["orgImpact"] == {}


def test_the_model_reads_a_goals_values_by_name(eng: Engagement) -> None:
    import agents_router
    from alignment_router import AlignmentStreamModel

    row = _goal_row(eng)
    said = {value: [f"Better {value}"] for value in LABELS}
    eng.ok("PATCH", f"/teleology/{eng.id}/rows/{row['id']}", {"orgAmbitions": said})
    stream = _gap_analysis(eng)
    prompt = agents_router._serialize_stream_alignment(
        AlignmentStreamModel.model_validate(stream)
    )
    for value, label in LABELS.items():
        assert f"{label}: Better {value}" in prompt


# --- Both files --------------------------------------------------------------------

# What a person could type, and what a PDF or a spreadsheet could take it for.
TYPED = {
    "revenue": "=1+1",
    "cost": "+5% <b>margin",
    "cx": "-3 calls",
    "ttm": "@once",
    "ix": '=HYPERLINK(1) & one "sign-on"',
    "risk": "-1 <i>audit & 'finding'",
    "brand": "@press " + "x" * 493,
}


def test_both_files_say_each_value_as_it_was_typed(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from xml.sax.saxutils import escape

    handoff = HandoffEngagement(client)
    goals = {value: [line] for value, line in TYPED.items()}
    handoff.row(STREAM, "approved", goals=["Ship"], orgAmbitions=goals)
    handoff.initiative("accepted", name="Quantum-safe", orgImpact=TYPED)

    pack, _ = handoff.pack(monkeypatch)
    for value, label in LABELS.items():
        # Once for the goal, once for the initiative.
        assert pack.count(f"{label}: {escape(TYPED[value])}") == 2, value

    [line] = handoff.sheet()
    columns = list(line)
    assert columns[columns.index("Changes") + 1 : -1] == list(LABELS.values())
    assert {value: line[LABELS[value]] for value in LABELS} == {
        value: f"'{said}" for value, said in TYPED.items()
    }


def test_right_to_left_text_is_in_the_sheet_as_typed(client: TestClient) -> None:
    handoff = HandoffEngagement(client)
    handoff.initiative("accepted", name="A", orgImpact={"ix": "تجربة الموظفين"})
    [line] = handoff.sheet()
    assert line["Internal - Experience"] == "تجربة الموظفين"


# --- An engagement from before -------------------------------------------------------


def test_the_upgrade_changes_no_goal_and_no_initiative(eng: Engagement) -> None:
    """Rows that hold none, some and all of the first four, up and down."""
    rng = random.Random(109)
    some = [[], ["cost"], ["cx", "ttm"], FIRST_FOUR]
    goals, initiatives = {}, {}
    with db.engine.begin() as connection:
        for index, held in enumerate([*some, *rng.choices(some, k=20)]):
            ambitions = {value: [f"{value} {index}"] for value in held}
            impact = {value: f"{value} {index}" for value in held}
            goals[f"tel-{eng.id}-{index}"] = ambitions
            initiatives[f"init-{eng.id}-{index}"] = impact
            connection.execute(
                text(
                    "INSERT INTO teleology_rows (id, engagement_id, stream_type, "
                    "function_unit, goals, org_ambitions, approval_status, updated_at) "
                    "VALUES (:i, :e, 'o2c', :f, '[\"Ship\"]', CAST(:a AS jsonb), "
                    "'approved', '1')"
                ),
                {
                    "i": f"tel-{eng.id}-{index}",
                    "e": eng.id,
                    "f": f"fn-{index}",
                    "a": json.dumps(ambitions),
                },
            )
            connection.execute(
                text(
                    "INSERT INTO initiatives (id, engagement_id, name, narrative, "
                    "horizon, status, source, org_impact, created_at, updated_at) "
                    "VALUES (:i, :e, 'Old', '', 'next', 'draft', 'manual', "
                    "CAST(:m AS jsonb), '1', '1')"
                ),
                {
                    "i": f"init-{eng.id}-{index}",
                    "e": eng.id,
                    "m": json.dumps(impact),
                },
            )
    _write_purpose(eng)
    config = db._alembic_config()
    try:
        command.downgrade(config, THIS)  # a later one may have made more tables
        here = _digest("alembic_version", "client_purposes")
        command.downgrade(config, BEFORE)
        assert not sa.inspect(db.engine).has_table("client_purposes")
        assert _digest("alembic_version") == here
        command.upgrade(config, THIS)
        assert _digest("alembic_version", "client_purposes") == here
    finally:
        command.upgrade(config, "head")
    assert _stored(eng) is None and _read(eng) is None

    rows = eng.ok("GET", f"/teleology/{eng.id}")["rows"]
    shown = {row["id"]: row["orgAmbitions"] for row in rows if row["id"] in goals}
    assert shown == {i: {**NOTHING, **held} for i, held in goals.items()}
    listed = {i["id"]: i["orgImpact"] for i in eng.ok("GET", eng.initiatives())}
    assert listed == initiatives
    stored = _sql(
        "SELECT id, org_ambitions AS a FROM teleology_rows WHERE id LIKE :p",
        p=f"tel-{eng.id}-%",
    )
    assert {row["id"]: row["a"] for row in stored} == goals, "reading wrote"


# --- The client's purpose --------------------------------------------------------------

STATEMENT = "Keep every home warm at a price people can pay."


def _path(eng: Engagement) -> str:
    return f"/verdicts/{eng.id}/purpose"


def _read(eng: Engagement, by: dict = CONSULTANT) -> dict | None:
    return eng.ok("GET", _path(eng), by=by)


def _put(
    eng: Engagement, opened: dict | None = None, by: dict = CONSULTANT, **said: object
) -> httpx.Response:
    body = {"statement": STATEMENT, "ambitions": {}, **said}
    if opened is not None:
        body["expectedUpdatedAt"] = opened["updatedAt"]
    # As the browser sends it: a lone surrogate is legal in JSON.
    return eng.client.request(
        "PUT",
        f"/api/v1{_path(eng)}",
        content=json.dumps(body),
        headers={**by, "Content-Type": "application/json"},
    )


def _write_purpose(eng: Engagement, **said: object) -> dict:
    answer = _put(eng, **said)
    assert answer.status_code == 200, answer.text
    return answer.json()


def _stored(eng: Engagement) -> dict | None:
    rows = _sql("SELECT * FROM client_purposes WHERE engagement_id = :e", e=eng.id)
    assert len(rows) <= 1
    return rows[0] if rows else None


def test_a_purpose_nobody_wrote_is_not_an_empty_one(eng: Engagement) -> None:
    assert eng.call("GET", _path(eng)).text == "null"
    assert _stored(eng) is None


@EACH_AND_ALL
def test_a_consultant_writes_the_purpose(eng: Engagement, named: list[str]) -> None:
    said = {value: [f"Better {value}", "And <b>more & more"] for value in named}
    written = _write_purpose(eng, ambitions=said)
    assert written == {
        "statement": STATEMENT,
        "ambitions": {**NOTHING, **said},
        "updatedBy": "inv-consultant",
        "updatedAt": written["updatedAt"],
    }
    assert _read(eng) == written
    stored = _stored(eng)
    assert stored == {
        "engagement_id": eng.id,
        "statement": STATEMENT,
        "ambitions": said,
        "updated_by_id": "inv-consultant",
        "updated_by_name": "inv-consultant",
        "updated_at": written["updatedAt"],
    }
    [event] = eng.audit("purpose.edited")
    fields = {"fields": ["statement", "ambitions"]}
    assert (event["actor_id"], event["detail"]) == ("inv-consultant", fields)
    # An earlier wording would outlive the engagement in the trail.
    assert "warm" not in json.dumps(event["detail"])


def test_the_purpose_is_rewritten_by_somebody_else(client: TestClient) -> None:
    eng = Engagement(client)
    other = _headers("inv-second", "consultant")
    _join(eng, {"userId": "inv-second", "role": "consultant"})
    first = _write_purpose(eng, ambitions={"risk": ["Quantum-safe"]})
    second = _put(eng, first, other, statement="Warm homes.").json()
    assert second["statement"] == "Warm homes."
    assert second["ambitions"] == NOTHING, "what was sent is all there is"
    assert second["updatedBy"] == "inv-second"
    assert second["updatedAt"] > first["updatedAt"]
    third = _put(
        eng, second, ambitions={"ix": ["One sign-on"]}, statement="Warm homes."
    )
    assert third.status_code == 200, third.text
    assert [e["detail"]["fields"] for e in eng.audit("purpose.edited")] == [
        ["statement", "ambitions"],
        ["statement", "ambitions"],
        ["ambitions"],
    ]


def _join(eng: Engagement, person: dict) -> None:
    with db.engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE engagements SET participants = participants || "
                "CAST(:p AS jsonb) WHERE id = :e"
            ),
            {"p": json.dumps([person]), "e": eng.id},
        )


def test_the_same_purpose_again_writes_nothing(eng: Engagement) -> None:
    written = _write_purpose(eng, ambitions={"cx": ["One call"]})
    before = _digest()
    # An empty list, white space and a line break say nothing new.
    same = _put(
        eng,
        written,
        statement=f"  {STATEMENT.replace(' ', chr(10), 1)} ",
        ambitions={"cx": [" One  call "], "cost": []},
    )
    assert same.json() == written
    assert _digest() == before


BAD = [
    {"statement": ""},
    {"statement": " \n "},
    {"statement": None},
    {"statement": "x" * 501},
    {"statement": "a\x00b"},
    {"statement": "a\x07b"},
    {"statement": "a\ud800b"},
    {"ambitions": None},
    {"ambitions": {"speed": ["Faster"]}},
    {"ambitions": {"Cost": ["Lower"]}},
    {"ambitions": {"cost": "Lower"}},
    {"ambitions": {"cost": ["  "]}},
    {"ambitions": {"cost": [5]}},
    {"ambitions": {"cost": ["x" * 501]}},
    {"ambitions": {"ix": ["a\x00b"]}},
    {"ambitions": {"brand": ["x"] * 21}},
    {"colour": "red"},
]


@pytest.mark.parametrize("bad", BAD, ids=lambda bad: ascii(bad)[:40])
def test_a_bad_purpose_is_refused_and_nothing_is_stored(
    eng: Engagement, bad: dict
) -> None:
    before = _digest()
    assert _put(eng, **bad).status_code == 422
    assert _digest() == before
    written = _write_purpose(eng)
    before = _digest()
    assert _put(eng, written, **bad).status_code == 422
    assert _digest() == before


def test_the_longest_purpose_is_taken_whole(eng: Engagement) -> None:
    most = {value: ["é" * 500] * 20 for value in LABELS}
    written = _write_purpose(eng, statement="ß" * 500, ambitions=most)
    assert (written["statement"], written["ambitions"]) == ("ß" * 500, most)


def test_a_purpose_on_an_older_version_is_refused(eng: Engagement) -> None:
    first = _write_purpose(eng)
    second = _put(eng, first, statement="Warm homes.").json()
    before = _digest()
    for late in (
        _put(eng, first, statement="Mine"),
        _put(eng, None, statement="Mine"),  # opened when there was none
        _put(eng, {"updatedAt": "2020"}, statement="Warm homes."),  # also unchanged
    ):
        assert late.status_code == 409, late.text
        assert "inv-consultant changed the purpose" in late.json()["detail"]
    assert _digest() == before
    assert _read(eng) == second


def test_a_purpose_that_is_gone_is_not_written_back(eng: Engagement) -> None:
    """Somebody went back to the older version and forward again meanwhile."""
    answer = _put(eng, {"updatedAt": "2026"})
    assert answer.status_code == 409, answer.text
    assert _stored(eng) is None


def test_who_may_read_and_write_the_purpose(client: TestClient) -> None:
    """Written by hand: the client's level in the owner's decision 3."""
    low = _headers("inv-low", "consultant")  # recorded as a stakeholder
    table = [
        # who, reads, writes
        (CONSULTANT, 200, 200),
        (SALES, 200, 403),
        (low, 200, 403),
        (STRANGER, 404, 404),
    ]
    for who, reads, writes in table:
        for there in (False, True):
            eng, neighbour = Engagement(client), Engagement(client)
            _join(eng, {"userId": "inv-low", "role": "stakeholder"})
            theirs = _write_purpose(neighbour)
            opened = _write_purpose(eng) if there else None
            before = _digest()
            case = (who["X-OTS-User-Id"], there)
            assert eng.call("GET", _path(eng), by=who).status_code == reads, case
            assert _digest() == before, case
            answer = _put(eng, opened, who, statement="Mine")
            assert answer.status_code == writes, (case, answer.text)
            assert (_digest() == before) == (writes != 200), case
            assert _read(neighbour) == theirs, case


# --- Two people at once ------------------------------------------------------------------

THEIRS = "Theirs"


def _typing(eng: Engagement, opened: dict | None) -> Callable[[Session], None]:
    """Somebody else's write, not committed yet."""

    def first(session: Session) -> None:
        change = (
            "UPDATE client_purposes SET statement = :s, updated_by_name = 'Pat', "
            "updated_at = '2999' WHERE engagement_id = :e"
            if opened
            else "INSERT INTO client_purposes (engagement_id, statement, ambitions, "
            "updated_by_id, updated_by_name, updated_at) "
            "VALUES (:e, :s, '{}', 'pat', 'Pat', '2999')"
        )
        session.execute(text(change), {"s": THEIRS, "e": eng.id})

    return first


@pytest.mark.parametrize("there", [False, True], ids=["first", "change"])
def test_the_second_of_two_writes_is_told(eng: Engagement, there: bool) -> None:
    opened = _write_purpose(eng) if there else None
    events = len(eng.audit("purpose.edited"))
    answer = _second_visit(
        _typing(eng, opened), lambda: _put(eng, opened, statement="Mine")
    )
    assert answer.status_code == 409, answer.text
    assert answer.json()["detail"].startswith("Pat changed the purpose")
    assert _stored(eng)["statement"] == THEIRS
    assert len(eng.audit("purpose.edited")) == events


@pytest.mark.parametrize("there", [False, True], ids=["first", "change"])
def test_a_write_that_was_taken_back_stops_nobody(eng: Engagement, there: bool) -> None:
    opened = _write_purpose(eng, ambitions={"cost": ["Less"]}) if there else None
    answer = _second_visit(
        _typing(eng, opened),
        lambda: _put(eng, opened, statement="Mine", ambitions={"ix": ["Calm"]}),
        commit=False,
    )
    assert answer.status_code == 200, answer.text
    stored = _stored(eng)
    assert (stored["statement"], stored["ambitions"]) == ("Mine", {"ix": ["Calm"]})


# --- With the engagement -------------------------------------------------------------------


def test_the_purpose_goes_with_its_engagement(eng: Engagement) -> None:
    neighbour = Engagement(eng.client)
    _write_purpose(neighbour)
    _write_purpose(eng)
    assert eng.call("DELETE", f"/engagements/{eng.id}").status_code == 204
    assert _stored(eng) is None
    assert _stored(neighbour) is not None
