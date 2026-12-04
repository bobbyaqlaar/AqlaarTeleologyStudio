"""Credentials and connection checks for the Salesforce and Jira connectors.

Credentials come from the environment (root .env is loaded by main.py):

- Jira Cloud:   OTS_JIRA_EMAIL + OTS_JIRA_API_TOKEN (basic auth)
- Salesforce:   OTS_SF_CLIENT_ID + OTS_SF_CLIENT_SECRET
                (OAuth 2.0 client-credentials flow on the instance URL)

This module is credentials and reachability only. It validates them on
connect and hands the token or basic auth to the evidence adapters, which do
the reading: `evidence_salesforce.py` and `evidence_jira.py`. Nothing here
reads a client system for the preview any more — that produced no evidence
and no provenance, which is what slice 3 of the PB-083 architecture removed.

Failures raise ConnectorError with a workshop-friendly message; the router
surfaces them as the preview `error` field.
"""

from __future__ import annotations

import os

import httpx

SF_API_VERSION = "v61.0"
TIMEOUT = 20.0


class ConnectorError(Exception):
    """Connector call failed — message is safe to show in the UI."""


def configured(connector_type: str) -> bool:
    if connector_type == "jira":
        return bool(os.getenv("OTS_JIRA_EMAIL") and os.getenv("OTS_JIRA_API_TOKEN"))
    if connector_type == "salesforce":
        return bool(os.getenv("OTS_SF_CLIENT_ID") and os.getenv("OTS_SF_CLIENT_SECRET"))
    return False


def missing_credentials_hint(connector_type: str) -> str:
    envs = {
        "jira": "OTS_JIRA_EMAIL and OTS_JIRA_API_TOKEN",
        "salesforce": "OTS_SF_CLIENT_ID and OTS_SF_CLIENT_SECRET",
    }[connector_type]
    return (
        f"Connector not configured on the server — set {envs} in the API environment."
    )


# ---------------------------------------------------------------------------
# Jira Cloud


def _jira_auth() -> tuple[str, str]:
    return (os.environ["OTS_JIRA_EMAIL"], os.environ["OTS_JIRA_API_TOKEN"])


async def jira_validate(instance_url: str) -> None:
    """Check credentials against the instance; raises ConnectorError."""
    url = f"{instance_url.rstrip('/')}/rest/api/3/myself"
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            response = await client.get(url, auth=_jira_auth())
    except httpx.HTTPError as exc:
        raise ConnectorError(f"Jira unreachable at {instance_url}: {exc}") from exc
    if response.status_code == 200:
        return
    if response.status_code in (401, 403):
        raise ConnectorError("Jira rejected the credentials (check email/API token).")
    raise ConnectorError(f"Jira returned HTTP {response.status_code} for {url}.")


# ---------------------------------------------------------------------------
# Salesforce


async def _sf_token(
    instance_url: str, *, transport: httpx.AsyncBaseTransport | None = None
) -> str:
    """An access token for this instance.

    `transport` exists so a caller's tests can drive the whole extract,
    token call included, through one `httpx.MockTransport`. Without it a
    test of an adapter would reach the real network on this call alone.
    """
    url = f"{instance_url.rstrip('/')}/services/oauth2/token"
    data = {
        "grant_type": "client_credentials",
        "client_id": os.environ["OTS_SF_CLIENT_ID"],
        "client_secret": os.environ["OTS_SF_CLIENT_SECRET"],
    }
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT, transport=transport) as client:
            response = await client.post(url, data=data)
    except httpx.HTTPError as exc:
        raise ConnectorError(
            f"Salesforce unreachable at {instance_url}: {exc}"
        ) from exc
    if response.status_code != 200:
        detail = response.json().get("error_description", response.text[:120])
        raise ConnectorError(f"Salesforce auth failed: {detail}")
    return response.json()["access_token"]


async def salesforce_validate(instance_url: str) -> None:
    await _sf_token(instance_url)


VALIDATORS = {"jira": jira_validate, "salesforce": salesforce_validate}

# There is no SAMPLERS any more. Reading a client system without producing
# evidence is what slice 3 of the PB-083 architecture removed: extraction now
# lives in evidence_salesforce.py and evidence_jira.py, which store a snapshot
# with provenance. See .agent-rfc/designs/pb-083-evidence-slice-3.md.
