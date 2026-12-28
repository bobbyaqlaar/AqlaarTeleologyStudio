"""PB-163: the suites write to databases of their own, and drop nothing else."""

from __future__ import annotations

import os
import subprocess

import pytest
from sqlalchemy import create_engine, text

import db
import own_database
from conftest import _own_database_url, finished_runs
from endpoints import endpoint
from postgres_url import admin_url, app_url


def test_this_suite_is_connected_to_its_own_database() -> None:
    with db.engine.connect() as connection:
        name = connection.execute(text("select current_database()")).scalar_one()
    assert name == f"ots_test_{os.getpid()}"


@pytest.mark.parametrize(
    "name",
    ["ots", "postgres", "ots_e2e_2", "ots_test_", "ots_test_1; drop", "xots_test_1"],
)
def test_no_other_database_can_be_dropped_or_recreated(
    name: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    def _never(*_: object, **__: object) -> None:
        raise AssertionError(f"connected to act on {name}")

    monkeypatch.setattr(own_database, "create_engine", _never)
    for act in (own_database.drop, own_database.recreate):
        with pytest.raises(ValueError, match="not a test database"):
            act(name)


def test_recreate_empties_it_and_drop_removes_it() -> None:
    # A live process: a shard that finishes now drops those of dead ones.
    owner = subprocess.Popen(["sleep", "120"])
    name = f"ots_test_{owner.pid}"
    engine = create_engine(app_url(name))
    try:
        own_database.recreate(name)
        with engine.begin() as connection:
            connection.execute(text("create table left_behind (id int)"))
        # Still connected: a killed run, or an API the teardown runs before.
        held = engine.connect()
        own_database.recreate(name)
        held.invalidate()
        with engine.connect() as connection:
            left = connection.execute(text("select to_regclass('left_behind')"))
            assert left.scalar_one() is None
        assert name in own_database.names()
    finally:
        owner.kill()
        owner.wait()
        engine.dispose()
        own_database.drop(name)
    assert name not in own_database.names()


def test_only_finished_runs_lose_their_database() -> None:
    ended = subprocess.Popen(["true"])
    ended.wait()
    mine, theirs = f"ots_test_{os.getpid()}", f"ots_test_{ended.pid}"
    running = f"ots_test_{os.getppid()}"
    e2e = endpoint("profiles.e2e.database")
    names = [mine, theirs, running, "ots", "postgres", e2e]
    assert finished_runs(names, own_database.API_RUN) == [mine, theirs]


def test_the_browser_suites_database_is_not_the_apps() -> None:
    e2e = endpoint("profiles.e2e.database")
    assert e2e != endpoint("services.postgres.database")
    assert own_database.checked(e2e) == e2e
    assert admin_url().endswith("/postgres")


def test_a_config_that_names_the_apps_database_is_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(own_database, "endpoint", lambda _key: "ots")
    with pytest.raises(ValueError, match="not a test database"):
        own_database.checked("ots")


def test_without_a_credential_the_shells_database_is_not_used(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("OTS_TEST_ADMIN_URL", raising=False)
    monkeypatch.delenv("OTS_DB_PASSWORD", raising=False)
    assert _own_database_url() == ""
