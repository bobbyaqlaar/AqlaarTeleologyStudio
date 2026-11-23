"""An SSO token is consultant only when the token says consultant."""

from __future__ import annotations

from types import SimpleNamespace

import jwt
import pytest
from fastapi import HTTPException

from auth import claims_to_identity, decode_bearer, expected_audience


def test_role_order_and_missing_role() -> None:
    assert claims_to_identity({"sub": "a", "realm_access": {"roles": ["consultant"]}})[
        2
    ] == ("consultant")
    assert claims_to_identity({"sub": "a", "realm_access": {"roles": ["stakeholder"]}})[
        2
    ] == ("stakeholder")
    assert (
        claims_to_identity(
            {"sub": "a", "realm_access": {"roles": ["administrator", "consultant"]}}
        )[2]
        == "administrator"
    )
    assert (
        claims_to_identity(
            {"sub": "a", "realm_access": {"roles": ["consultant", "stakeholder"]}}
        )[2]
        == "stakeholder"
    )
    with pytest.raises(HTTPException) as denied:
        claims_to_identity({"sub": "a", "realm_access": {"roles": ["offline_access"]}})
    assert denied.value.status_code == 401
    with pytest.raises(HTTPException):
        claims_to_identity({"sub": "a"})


def test_empty_audience_setting_still_checks_ots_web(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("OTS_OIDC_AUDIENCE", "   ")
    assert expected_audience() == "ots-web"


def test_decode_bearer_verifies_audience(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, object] = {}

    def fake_decode(*_args: object, **kwargs: object) -> dict[str, str]:
        captured.update(kwargs)
        return {"sub": "u"}

    monkeypatch.setattr(jwt, "decode", fake_decode)
    monkeypatch.setitem(
        decode_bearer.__globals__,
        "_jwks_client",
        lambda: SimpleNamespace(
            get_signing_key_from_jwt=lambda _token: SimpleNamespace(key="k")
        ),
    )
    decode_bearer("Bearer token")
    assert captured["audience"] == "ots-web"
    options = captured["options"]
    assert isinstance(options, dict)
    assert options["verify_aud"] is True
