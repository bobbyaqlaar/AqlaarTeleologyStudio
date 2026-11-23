"""Auth off is a dev-profile setting. Unset ENVIRONMENT is not a dev profile."""

from __future__ import annotations

import sys
from collections.abc import Callable
from pathlib import Path

import pytest

API_DIR = Path(__file__).resolve().parents[1]
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))


def _guard() -> tuple[type[Exception], Callable[[], None]]:
    from auth import AuthModeRefused, refuse_auth_off_outside_dev

    return AuthModeRefused, refuse_auth_off_outside_dev


def test_off_refused_when_environment_unset(monkeypatch: pytest.MonkeyPatch) -> None:
    refused, refuse = _guard()
    monkeypatch.delenv("OTS_OIDC_ISSUER", raising=False)
    monkeypatch.delenv("OTS_AUTH_MODE", raising=False)
    monkeypatch.delenv("ENVIRONMENT", raising=False)
    with pytest.raises(refused, match="unset"):
        refuse()


def test_off_refused_in_production_and_staging(monkeypatch: pytest.MonkeyPatch) -> None:
    refused, refuse = _guard()
    monkeypatch.delenv("OTS_OIDC_ISSUER", raising=False)
    monkeypatch.setenv("OTS_AUTH_MODE", "off")
    for profile in ("production", "staging", "prod"):
        monkeypatch.setenv("ENVIRONMENT", profile)
        with pytest.raises(refused):
            refuse()


def test_off_allowed_only_for_named_dev_profiles(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _refused, refuse = _guard()
    monkeypatch.delenv("OTS_OIDC_ISSUER", raising=False)
    monkeypatch.setenv("OTS_AUTH_MODE", "off")
    for profile in ("dev", "development", "local", "test", "testing"):
        monkeypatch.setenv("ENVIRONMENT", profile)
        refuse()


def test_required_and_optional_stay_available_in_production(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _refused, refuse = _guard()
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("OTS_OIDC_ISSUER", "http://localhost:8081/realms/ots")
    for mode in ("required", "optional"):
        monkeypatch.setenv("OTS_AUTH_MODE", mode)
        refuse()
