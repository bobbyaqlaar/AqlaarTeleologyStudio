"""OIDC bearer-token auth (SSO, spec §15).

Enabled by setting OTS_OIDC_ISSUER (e.g. http://localhost:8081/realms/ots —
the docker-compose Keycloak dev realm). Modes via OTS_AUTH_MODE:

- "off"       (default when no issuer): X-OTS-User-* headers / demo actor.
  Startup refuses this unless ENVIRONMENT is dev, development, local, test,
  or testing. Unset is refused.
- "optional"  (default with an issuer): a valid Bearer token supplies the
  actor identity; requests without one fall back to headers/demo. Lets the
  web app adopt login incrementally.
- "required"  : ActorDep endpoints (reads and writes) reject requests
  without a valid token.

Tokens are RS256-verified against the issuer's JWKS (cached by PyJWKClient).
The audience defaults to ots-web. Realm roles that count are administrator,
stakeholder, and consultant. A token with none of those is rejected.
"""

from __future__ import annotations

import os
from functools import lru_cache

import jwt
from fastapi import HTTPException

OIDC_ISSUER = os.getenv("OTS_OIDC_ISSUER")

# Named dev profiles only. Unset is not one of them: OPERATIONS already treats
# an unset ENVIRONMENT as production for redaction.
_DEV_PROFILES = frozenset({"dev", "development", "local", "test", "testing"})


class AuthModeRefused(RuntimeError):
    """OTS_AUTH_MODE=off is not a production or staging configuration."""


def current_auth_mode() -> str:
    """Live mode. `off` is the default only when no issuer is configured."""
    issuer = os.getenv("OTS_OIDC_ISSUER")
    return os.getenv("OTS_AUTH_MODE", "optional" if issuer else "off")


AUTH_MODE = current_auth_mode()


def outside_dev_profile() -> str | None:
    """None in a named dev profile, else the sentence that says why not.

    The one reading of ENVIRONMENT for "may a dev-only setting run here":
    OTS_AUTH_MODE=off below, and OTS_LLM_PROVIDER=stub in llm.py (PB-129).
    """
    environment = os.getenv("ENVIRONMENT", "").strip().lower()
    if environment in _DEV_PROFILES:
        return None
    allowed = ", ".join(sorted(_DEV_PROFILES))
    return (
        f"is refused when ENVIRONMENT is {environment or 'unset'}. "
        f"Dev profiles: {allowed}."
    )


def refuse_auth_off_outside_dev() -> None:
    """Raise when auth is off and this process is not a named dev profile.

    Allowed profiles: dev, development, local, test, testing.
    """
    if current_auth_mode() != "off":
        return
    refusal = outside_dev_profile()
    if refusal:
        raise AuthModeRefused(f"OTS_AUTH_MODE=off {refusal}")


@lru_cache(maxsize=1)
def _jwks_client() -> jwt.PyJWKClient:
    return jwt.PyJWKClient(
        f"{OIDC_ISSUER}/protocol/openid-connect/certs", cache_keys=True
    )


_OTS_ROLES = ("administrator", "stakeholder", "consultant")


def expected_audience() -> str:
    """Client this API accepts. An empty setting still means ots-web."""
    audience = os.getenv("OTS_OIDC_AUDIENCE", "ots-web").strip()
    return audience or "ots-web"


def decode_bearer(authorization: str) -> dict:
    """Verify a `Bearer <jwt>` header value and return its claims."""
    token = authorization.removeprefix("Bearer ").strip()
    signing_key = _jwks_client().get_signing_key_from_jwt(token)
    return jwt.decode(
        token,
        signing_key.key,
        algorithms=["RS256"],
        issuer=OIDC_ISSUER,
        audience=expected_audience(),
        options={"verify_aud": True},
    )


def claims_to_identity(claims: dict) -> tuple[str, str, str]:
    """(id, name, role) from OIDC claims.

    Administrator wins when it is present, then stakeholder, then consultant.
    Any other realm role is not an OTS role.
    """
    raw_roles = claims.get("realm_access", {}).get("roles", [])
    roles = raw_roles if isinstance(raw_roles, list) else []
    role = next((candidate for candidate in _OTS_ROLES if candidate in roles), None)
    if role is None:
        raise unauthorized("Token has no OTS role")
    name = (
        claims.get("name")
        or claims.get("preferred_username")
        or claims.get("sub", "unknown")
    )
    return claims.get("sub", "unknown"), name, role


def unauthorized(detail: str) -> HTTPException:
    return HTTPException(
        status_code=401,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )
