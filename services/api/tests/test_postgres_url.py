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
    # PB-119: composed from the environment and the configured host, so the
    # expectation is built the same way rather than restated as a literal.
    monkeypatch.setenv("OTS_DB_USER", "a-user")
    monkeypatch.setenv("OTS_DB_PASSWORD", "a-password")
    assert admin_url() == "postgresql://a-user:a-password@localhost:5434/postgres"
    assert app_url("ots_ci_example") == (
        "postgresql+psycopg://a-user:a-password@localhost:5434/ots_ci_example"
    )


def test_unset_admin_url_with_no_credential_raises(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """No fallback rung: PB-119 removed the ots:ots this used to carry."""
    monkeypatch.delenv("OTS_TEST_ADMIN_URL", raising=False)
    monkeypatch.setenv("OTS_DB_USER", "a-user")
    monkeypatch.delenv("OTS_DB_PASSWORD", raising=False)
    with pytest.raises(RuntimeError, match="OTS_DB_PASSWORD"):
        admin_url()


def test_admin_url_honours_the_ci_override(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(
        "OTS_TEST_ADMIN_URL",
        "postgresql://test:test@localhost:5432/postgres",
    )
    assert admin_url() == "postgresql://test:test@localhost:5432/postgres"
    assert app_url("ots_ci_example") == (
        "postgresql+psycopg://test:test@localhost:5432/ots_ci_example"
    )
