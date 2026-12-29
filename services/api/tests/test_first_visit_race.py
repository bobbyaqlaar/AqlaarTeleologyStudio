"""Two people open a new engagement at once, and both see it (PB-164).

Two first reads used to insert the same rows, and the second answered 500. Each
test holds the race open with a real insert that is not committed yet: the
request reads no row, inserts, and waits for the first insert to finish. Nothing
is patched and nothing sleeps for a guessed time, so the order is always the same.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Iterator
from concurrent.futures import Future, ThreadPoolExecutor

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlmodel import Session, select

import db
from db_models import ProcessStateRow, TeleologyRowDB, ValueStreamRow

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
    first_row: TeleologyRowDB | ProcessStateRow,
    call: Callable[[], httpx.Response],
    *,
    then: list[TeleologyRowDB] | None = None,
    commit: bool = True,
) -> httpx.Response:
    """What `call` answers when `first_row` is stored between its read and insert.

    `then` is stored by the first visitor once `call` is waiting.
    """
    with ThreadPoolExecutor(max_workers=1) as pool, Session(db.engine) as first:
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
