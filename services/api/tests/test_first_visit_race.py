"""Two people open or write the same new thing at once, and both are served.

Two first reads used to insert the same rows, and the second answered 500
(PB-164). Three writes did too, and two step writes that did not collide doubled
the steps (PB-165). Each test holds the race open with a real transaction that is
not committed yet: the request waits for it. Nothing sleeps for a guessed time,
so the order is always the same.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Iterator
from concurrent.futures import Future, ThreadPoolExecutor

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlmodel import Session, SQLModel, select

import db
from db_models import (
    AuditEventRow,
    EngagementRow,
    MethodRow,
    ProcessStateRow,
    ProcessStepRow,
    TeleologyRowDB,
    ValueStreamRow,
)
from process_model_router import _lock_steps

HEADERS = {"X-OTS-Role": "consultant"}
STREAM = "o2c"
FIRST_XML = "<first/>"
FIRST_STAMP = "2026-01-01T00:00:00+00:00"


@pytest.fixture(scope="module")
def client() -> Iterator[TestClient]:
    from main import app

    # A 500 is an answer to assert on, as the browser gets it.
    yield TestClient(app, raise_server_exceptions=False)


@pytest.fixture
def engagement(client: TestClient) -> str:
    created = client.post(
        "/api/v1/engagements",
        json={"name": "First visit", "client": "Zeta", "industry": "generic"},
        headers=HEADERS,
    )
    assert created.status_code == 200, created.text
    return created.json()["id"]


def _first_goal_row(engagement_id: str, stream: str = STREAM) -> TeleologyRowDB:
    return TeleologyRowDB(
        id=f"tel-{stream}-stream-{engagement_id[-8:]}",
        engagement_id=engagement_id,
        stream_type=stream,
        gaps=["Typed by the first visitor"],
        updated_at=FIRST_STAMP,
    )


def _first_process(engagement_id: str) -> ProcessStateRow:
    return ProcessStateRow(
        engagement_id=engagement_id,
        stream_type=STREAM,
        bpmn_xml=FIRST_XML,
        element_meta={},
        updated_at=FIRST_STAMP,
    )


def _wait_until_blocked(first: Session, request: Future) -> None:
    """Return once some connection waits for `first`; fail if none ever does."""
    pid = first.connection().execute(text("SELECT pg_backend_pid()")).scalar_one()
    waiting = text(
        "SELECT count(*) FROM pg_stat_activity WHERE :pid = ANY(pg_blocking_pids(pid))"
    )
    deadline = time.monotonic() + 20
    with db.engine.connect().execution_options(isolation_level="AUTOCOMMIT") as watch:
        while time.monotonic() < deadline:
            if watch.execute(waiting, {"pid": pid}).scalar_one():
                return
            assert not request.done(), "the request did not wait for the first insert"
            time.sleep(0.02)
    raise AssertionError("no request waited for the first insert")


def _second_visit(
    first_row: SQLModel | Callable[[Session], None],
    call: Callable[[], httpx.Response],
    *,
    then: list[TeleologyRowDB] | None = None,
    commit: bool = True,
) -> httpx.Response:
    """What `call` answers when `first_row` is stored between its read and insert.

    `first_row` may be a function that does the first visitor's work instead.
    `then` is stored by the first visitor once `call` is waiting.
    """
    with ThreadPoolExecutor(max_workers=1) as pool, Session(db.engine) as first:
        if callable(first_row):
            first_row(first)
        else:
            first.add(first_row)
        first.flush()
        request = pool.submit(call)
        try:
            _wait_until_blocked(first, request)
            first.add_all(then or [])
            first.flush()
        except BaseException:
            first.rollback()  # or the pool would wait for the request for ever
            raise
        if commit:
            first.commit()
        else:
            first.rollback()
        return request.result(timeout=30)


def test_the_second_first_visit_to_the_goals_gets_the_first_ones_rows(
    client: TestClient, engagement: str
) -> None:
    answer = _second_visit(
        _first_goal_row(engagement),
        lambda: client.get(f"/api/v1/teleology/{engagement}", headers=HEADERS),
    )

    assert answer.status_code == 200, answer.text
    rows = answer.json()["rows"]
    with Session(db.engine) as session:
        stored = session.exec(
            select(TeleologyRowDB).where(TeleologyRowDB.engagement_id == engagement)
        ).all()
    # The other processes' rows are this request's own, and are stored with it.
    assert len(rows) > 1
    assert sorted(r["id"] for r in rows) == sorted(r.id for r in stored)
    assert [r["gaps"] for r in rows if r["streamType"] == STREAM] == [
        ["Typed by the first visitor"]
    ]


def test_two_first_visits_to_the_goals_never_wait_for_each_other(
    client: TestClient, engagement: str
) -> None:
    """Rows go in by name. A request that held a later row would deadlock here."""
    with Session(db.engine) as session:
        streams = sorted(
            session.exec(
                select(ValueStreamRow.type).where(
                    ValueStreamRow.engagement_id == engagement,
                    ValueStreamRow.baseline_loaded,
                )
            ).all()
        )
    assert len(streams) > 1
    lowest, *later = [_first_goal_row(engagement, stream) for stream in streams]
    answer = _second_visit(
        lowest,
        lambda: client.get(f"/api/v1/teleology/{engagement}", headers=HEADERS),
        then=later,
    )

    assert answer.status_code == 200, answer.text
    assert [r["gaps"] for r in answer.json()["rows"]] == [
        ["Typed by the first visitor"]
    ] * len(streams)


def test_the_second_first_visit_to_a_process_gets_the_first_ones_diagram(
    client: TestClient, engagement: str
) -> None:
    path = f"/api/v1/process/{engagement}/{STREAM}"
    answer = _second_visit(
        _first_process(engagement), lambda: client.get(path, headers=HEADERS)
    )

    assert answer.status_code == 200, answer.text
    assert answer.json()["bpmnXml"] == FIRST_XML
    # The stamp is quoted back on the next save. This request's own would be 409.
    saved = client.put(
        path,
        json={
            "bpmnXml": "<second/>",
            "expectedUpdatedAt": answer.json()["updatedAt"],
        },
        headers=HEADERS,
    )
    assert saved.status_code == 200, saved.text


def test_a_first_save_that_loses_the_race_is_kept(
    client: TestClient, engagement: str
) -> None:
    path = f"/api/v1/process/{engagement}/{STREAM}"
    answer = _second_visit(
        _first_process(engagement),
        lambda: client.put(path, json={"bpmnXml": "<saved/>"}, headers=HEADERS),
    )

    assert answer.status_code == 200, answer.text
    assert client.get(path, headers=HEADERS).json()["bpmnXml"] == "<saved/>"


@pytest.mark.parametrize("page", ["teleology", "process"])
def test_a_first_visit_that_is_undone_leaves_the_second_one_whole(
    client: TestClient, engagement: str, page: str
) -> None:
    path, first_row = {
        "teleology": (f"/api/v1/teleology/{engagement}", _first_goal_row(engagement)),
        "process": (
            f"/api/v1/process/{engagement}/{STREAM}",
            _first_process(engagement),
        ),
    }[page]
    answer = _second_visit(
        first_row, lambda: client.get(path, headers=HEADERS), commit=False
    )

    assert answer.status_code == 200, answer.text
    assert client.get(path, headers=HEADERS).json() == answer.json()


def test_adding_a_function_somebody_just_added_returns_theirs(
    client: TestClient, engagement: str
) -> None:
    theirs = TeleologyRowDB(
        id=f"tel-{STREAM}-finance-{engagement[-8:]}",
        engagement_id=engagement,
        stream_type=STREAM,
        function_unit="finance",
        gaps=["Typed by the first visitor"],
        updated_at=FIRST_STAMP,
    )
    body = {"streamType": STREAM, "functionUnit": "finance"}
    path = f"/api/v1/teleology/{engagement}/rows"
    answer = _second_visit(
        theirs, lambda: client.post(path, json=body, headers=HEADERS)
    )

    assert answer.status_code == 200, answer.text
    assert answer.json()["gaps"] == ["Typed by the first visitor"]
    # Nothing was added by this request, so it is not in the audit trail.
    assert _added_events(engagement) == 0
    body["functionUnit"] = "sales"
    assert client.post(path, json=body, headers=HEADERS).status_code == 200
    assert _added_events(engagement) == 1


def _added_events(engagement_id: str) -> int:
    with Session(db.engine) as session:
        return len(
            session.exec(
                select(AuditEventRow).where(
                    AuditEventRow.engagement_id == engagement_id,
                    AuditEventRow.action == "teleology.row_added",
                )
            ).all()
        )


@pytest.mark.parametrize("status", ["draft", "approved"])
def test_a_draft_goes_beside_what_was_stored_while_it_was_written(
    client: TestClient,
    engagement: str,
    status: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def _llm(*_args: object, **_kwargs: object) -> tuple[dict, str]:
        rows = [
            {"functionUnit": unit, "gaps": ["Drafted"]} for unit in (None, "finance")
        ]
        return {"rows": rows}, "stub"

    monkeypatch.setattr("agents_router.generate_json", _llm)
    # The draft reads the process, so somebody has opened it.
    client.get(f"/api/v1/process/{engagement}/{STREAM}", headers=HEADERS)
    theirs = _first_goal_row(engagement)
    theirs.approval_status = status
    answer = _second_visit(
        theirs,
        lambda: client.post(
            f"/api/v1/agents/{engagement}/{STREAM}/draft-teleology", headers=HEADERS
        ),
    )

    assert answer.status_code == 200, answer.text
    assert [(r["functionUnit"], r["action"]) for r in answer.json()["rows"]] == [
        (None, "updated" if status == "draft" else "skipped_not_draft"),
        ("finance", "created"),
    ]
    matrix = client.get(f"/api/v1/teleology/{engagement}", headers=HEADERS).json()
    gaps = {
        r["functionUnit"]: r["gaps"]
        for r in matrix["rows"]
        if r["streamType"] == STREAM
    }
    typed = ["Typed by the first visitor"]
    assert gaps == {
        None: typed + ["Drafted"] if status == "draft" else typed,
        "finance": ["Drafted"],
    }


def test_a_draft_keeps_what_is_typed_while_it_is_being_added(
    client: TestClient, engagement: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def _llm(*_args: object, **_kwargs: object) -> tuple[dict, str]:
        return {"rows": [{"functionUnit": None, "gaps": ["Drafted"]}]}, "stub"

    monkeypatch.setattr("agents_router.generate_json", _llm)
    client.get(f"/api/v1/process/{engagement}/{STREAM}", headers=HEADERS)
    # Both pages were opened before, so the row is stored and nothing is inserted.
    client.get(f"/api/v1/teleology/{engagement}", headers=HEADERS)

    def _type(session: Session) -> None:
        row = session.get_one(TeleologyRowDB, _first_goal_row(engagement).id)
        row.gaps = ["Typed meanwhile"]
        session.add(row)

    answer = _second_visit(
        _type,
        lambda: client.post(
            f"/api/v1/agents/{engagement}/{STREAM}/draft-teleology", headers=HEADERS
        ),
    )

    assert answer.status_code == 200, answer.text
    with Session(db.engine) as session:
        stored = session.get_one(TeleologyRowDB, _first_goal_row(engagement).id)
        assert stored.gaps == ["Typed meanwhile", "Drafted"]


def _seed(client: TestClient, engagement_id: str) -> httpx.Response:
    return client.post(
        f"/api/v1/process-model/{engagement_id}/{STREAM}/seed-from-baseline",
        headers=HEADERS,
    )


def test_steps_loaded_during_a_first_visit_keep_its_tags(
    client: TestClient, engagement: str
) -> None:
    visit = _first_process(engagement)
    visit.element_meta = {"Task_1": {"functionUnit": "finance"}}
    # `then` needs a share of the engagement's key, which the step write must not hold.
    answer = _second_visit(
        visit, lambda: _seed(client, engagement), then=[_first_goal_row(engagement)]
    )

    assert answer.status_code == 200, answer.text
    assert answer.json()["steps"]
    state = client.get(f"/api/v1/process/{engagement}/{STREAM}", headers=HEADERS).json()
    assert answer.json()["steps"][0]["label"] in state["bpmnXml"]
    assert state["elementMeta"] == {"Task_1": {"functionUnit": "finance"}}
    assert state["updatedAt"] != FIRST_STAMP


def _add_step_first(engagement_id: str, method_id: str) -> Callable[[Session], None]:
    """What adding the step "First step" does, up to its commit."""

    def _write(session: Session) -> None:
        session.get(EngagementRow, engagement_id, with_for_update={"key_share": True})
        # A method of its own: seeding deletes the ones its old steps used.
        own = MethodRow(
            id=f"method-first-{engagement_id}",
            actor_id=session.get_one(MethodRow, method_id).actor_id,
            engagement_id=engagement_id,
            name="First step",
            created_at=FIRST_STAMP,
        )
        session.add(own)
        session.flush()
        session.add(
            ProcessStepRow(
                id=f"step-first-{engagement_id}",
                engagement_id=engagement_id,
                stream_type=STREAM,
                method_id=own.id,
                seq=500,
                label="First step",
            )
        )
        state = session.get_one(ProcessStateRow, (engagement_id, STREAM))
        state.updated_at = FIRST_STAMP
        session.add(state)

    return _write


@pytest.mark.parametrize("write", ["seed", "import", "add", "change", "delete"])
def test_two_step_writes_take_turns(
    client: TestClient, engagement: str, write: str
) -> None:
    base = f"/api/v1/process-model/{engagement}/{STREAM}"
    seeded = _seed(client, engagement).json()["steps"]
    step = seeded[0]
    one = f"{base}/steps/{step['id']}"
    new = {"methodId": step["methodId"], "label": "Second step"}
    answer = _second_visit(
        _add_step_first(engagement, step["methodId"]),
        {
            "seed": lambda: _seed(client, engagement),
            "import": lambda: client.post(f"{base}/seed-from-process", headers=HEADERS),
            "add": lambda: client.post(f"{base}/steps", json=new, headers=HEADERS),
            "change": lambda: client.patch(
                one, json={"label": "Second step"}, headers=HEADERS
            ),
            "delete": lambda: client.delete(one, headers=HEADERS),
        }[write],
    )

    assert answer.status_code == 200, answer.text
    steps = answer.json()["steps"]
    replaced = write in ("seed", "import")
    grown = {"seed": 0, "import": 0, "add": 2, "change": 1, "delete": 0}[write]
    assert len(steps) == len(seeded) + grown
    assert len({s["seq"] for s in steps}) == len(steps)
    xml = client.get(f"/api/v1/process/{engagement}/{STREAM}", headers=HEADERS).json()[
        "bpmnXml"
    ]
    # The stored diagram is made from every step, whoever added it.
    assert ("First step" in xml) is not replaced
    assert ("Second step" in xml) is (write in ("add", "change"))


def test_a_first_visit_does_not_wait_for_a_step_write(
    client: TestClient, engagement: str
) -> None:
    """Its rows point at the engagement, so FOR UPDATE would hold it up."""
    with ThreadPoolExecutor(max_workers=1) as pool, Session(db.engine) as writer:
        _lock_steps(writer, engagement)
        visit = pool.submit(
            client.get, f"/api/v1/process/{engagement}/{STREAM}", headers=HEADERS
        )
        try:
            answer = visit.result(timeout=10)
        finally:
            writer.rollback()  # or the pool would wait for the visit for ever
    assert answer.status_code == 200, answer.text
