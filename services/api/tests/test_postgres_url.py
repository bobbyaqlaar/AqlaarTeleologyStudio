"""The test database host is explicit. It does not follow OTS_DATABASE_URL."""

from __future__ import annotations

import pytest

from postgres_url import admin_url, app_url


def test_unset_admin_url_is_local_compose(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("OTS_TEST_ADMIN_URL", raising=False)
    monkeypatch.setenv(
        "OTS_DATABASE_URL",
        "postgresql+psycopg://other:other@db.example:5432/prod",
    )
    assert admin_url() == "postgresql://ots:ots@localhost:5434/postgres"
    assert app_url("ots_ci_example") == (
        "postgresql+psycopg://ots:ots@localhost:5434/ots_ci_example"
    )


def test_admin_url_honours_the_ci_override(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(
        "OTS_TEST_ADMIN_URL",
        "postgresql://test:test@localhost:5432/postgres",
    )
    assert admin_url() == "postgresql://test:test@localhost:5432/postgres"
    assert app_url("ots_ci_example") == (
        "postgresql+psycopg://test:test@localhost:5432/ots_ci_example"
    )
