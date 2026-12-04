"""Salesforce discovery, and the allowlist D-16 asked for.

PB-083 slice 3. Driven through `httpx.MockTransport`, so no monkeypatching of
module globals and no live org. **These adapters have never run against a real
Salesforce org** — there are no credentials here (PB-001 is operator setup) —
so what is pinned is the request this code makes and what it does with a
response, not that an org answers that way.
"""

from __future__ import annotations

import asyncio
import json

import httpx
import pytest

from connector_clients import ConnectorError
from evidence_salesforce import extract_salesforce, is_sf_identifier, resolve_mapping

DESCRIBE = {
    "fields": [
        {
            "name": "StageName",
            "type": "picklist",
            "nillable": False,
            "referenceTo": [],
        },
        {
            "name": "AccountId",
            "type": "reference",
            "nillable": True,
            "referenceTo": ["Account"],
        },
    ]
}


def _transport(
    *,
    describe: dict | None = None,
    record: dict | None = None,
    seen: list[httpx.Request] | None = None,
    describe_status: int = 200,
    query_status: int = 200,
):
    def handler(request: httpx.Request) -> httpx.Response:
        if seen is not None:
            seen.append(request)
        if request.url.path.endswith("/oauth2/token"):
            return httpx.Response(200, json={"access_token": "token-xyz"})
        if "/describe" in request.url.path:
            if describe_status != 200:
                return httpx.Response(describe_status, json={})
            return httpx.Response(
                200, json=describe if describe is not None else DESCRIBE
            )
        if request.url.path.endswith("/query"):
            if query_status != 200:
                return httpx.Response(query_status, json={})
            return httpx.Response(
                200, json={"records": [record] if record is not None else []}
            )
        return httpx.Response(404, json={})

    return httpx.MockTransport(handler)


@pytest.fixture(autouse=True)
def _credentials(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OTS_SF_CLIENT_ID", "id")
    monkeypatch.setenv("OTS_SF_CLIENT_SECRET", "secret")


def _extract(**kwargs):
    """The repo runs async code in tests with asyncio.run, not a plugin."""
    return asyncio.run(
        extract_salesforce(
            "https://acme.my.salesforce.com",
            extracted_by="user-consultant",
            objects=("Opportunity",),
            **kwargs,
        )
    )


def test_discovery_becomes_schema_fields_with_provenance() -> None:
    doc = _extract(transport=_transport(record={"StageName": "Closed Won"}))

    assert doc.source_kind == "api"
    assert doc.source_system == "salesforce"
    assert doc.source_name == "https://acme.my.salesforce.com"
    assert doc.extracted_by == "user-consultant"
    assert doc.extract_id
    assert doc.contract_version == "1.2"
    assert [(f.object_name, f.field_name) for f in doc.schema_fields] == [
        ("Opportunity", "StageName"),
        ("Opportunity", "AccountId"),
    ]


def test_the_described_types_and_relationships_are_kept() -> None:
    doc = _extract(transport=_transport())
    by_name = {f.field_name: f for f in doc.schema_fields}

    assert by_name["StageName"].data_type == "picklist"
    assert by_name["StageName"].nullable is False
    assert by_name["AccountId"].relates_to == "Account"
    assert by_name["StageName"].relates_to is None


def test_an_example_value_comes_from_the_sampled_record() -> None:
    doc = _extract(transport=_transport(record={"StageName": "Closed Won"}))
    by_name = {f.field_name: f for f in doc.schema_fields}

    assert by_name["StageName"].example_value == "Closed Won"
    # Nothing was observed for this one. That is not "the field is empty".
    assert by_name["AccountId"].example_value is None


def test_only_discovered_names_reach_the_query() -> None:
    """The allowlist: the SOQL is built from describe, not from a mapping."""
    seen: list[httpx.Request] = []
    _extract(transport=_transport(record={"StageName": "x"}, seen=seen))

    queries = [r for r in seen if r.url.path.endswith("/query")]
    assert len(queries) == 1
    soql = queries[0].url.params["q"]
    assert soql.startswith("SELECT StageName, AccountId FROM Opportunity")
    assert "StageName" in soql and "AccountId" in soql


def test_an_object_the_org_does_not_have_is_skipped_not_invented() -> None:
    with pytest.raises(ConnectorError) as caught:
        _extract(transport=_transport(describe_status=404))
    assert "no schema" in str(caught.value)


def test_a_failed_query_still_yields_the_schema_without_examples() -> None:
    doc = _extract(transport=_transport(query_status=400))

    assert len(doc.schema_fields) == 2
    assert all(f.example_value is None for f in doc.schema_fields)


def test_an_unreachable_org_raises_and_stores_nothing() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/oauth2/token"):
            return httpx.Response(200, json={"access_token": "t"})
        raise httpx.ConnectError("no route to host")

    with pytest.raises(ConnectorError) as caught:
        _extract(transport=httpx.MockTransport(handler))
    assert "unreachable" in str(caught.value)


def test_a_long_value_is_clipped_not_stored_whole() -> None:
    doc = _extract(transport=_transport(record={"StageName": "y" * 5000}))
    by_name = {f.field_name: f for f in doc.schema_fields}

    assert len(by_name["StageName"].example_value) == 500


def test_no_credential_reaches_the_document() -> None:
    doc = _extract(transport=_transport(record={"StageName": "x"}))
    serialised = json.dumps(doc.model_dump(by_alias=True))

    assert "token-xyz" not in serialised
    assert "secret" not in serialised


def test_a_mapping_resolves_to_an_object_and_a_field() -> None:
    assert resolve_mapping("Opportunity.StageName") == ("opportunity", "stagename")
    assert resolve_mapping("  Opportunity.StageName  ") == (
        "opportunity",
        "stagename",
    )
    assert resolve_mapping("StageName") is None
    assert resolve_mapping("") is None
    assert resolve_mapping(".StageName") is None


def test_the_identifier_guard_still_refuses_injection() -> None:
    """Defence in depth behind the allowlist, not the only check any more."""
    assert is_sf_identifier("Opportunity") is True
    assert is_sf_identifier("Custom_Field__c") is True

    assert is_sf_identifier("") is False
    assert is_sf_identifier("1Opportunity") is False
    assert is_sf_identifier("Name FROM User") is False
    assert is_sf_identifier("Id) OR (1=1") is False
    assert is_sf_identifier("Id'--") is False
    assert is_sf_identifier("a" * 81) is False
