"""Jira discovery: the field catalogue, then example values from issues.

PB-083 slice 3. Driven through `httpx.MockTransport`, so no monkeypatching of
module globals and no live site. **This adapter has never run against a real
Jira site** — there are no credentials here (PB-001 is operator setup) — so
what is pinned is the request this code makes and what it does with a
response, not that Jira answers that way.
"""

from __future__ import annotations

import asyncio
import json

import httpx
import pytest

from connector_clients import ConnectorError
from evidence_jira import OBJECT_NAME, extract_jira, resolve_mapping

CATALOGUE = [
    {"id": "priority", "name": "Priority", "schema": {"type": "priority"}},
    {"id": "status", "name": "Status", "schema": {"type": "status"}},
    {"id": "labels", "name": "Labels", "schema": {"type": "array"}},
    {"id": "summary", "name": "Summary", "schema": {"type": "string"}},
]

ISSUES = {
    "issues": [
        {
            "fields": {
                "priority": {"name": "High"},
                "status": None,
                "labels": [],
                "summary": "Credit check stuck",
            }
        },
        {
            "fields": {
                "priority": {"name": "Low"},
                "status": {"name": "Done"},
                "labels": ["billing", "urgent"],
                "summary": "Older issue",
            }
        },
    ]
}


def _transport(
    *,
    catalogue: object = None,
    issues: object = None,
    seen: list[httpx.Request] | None = None,
    catalogue_status: int = 200,
    issues_status: int = 200,
):
    def handler(request: httpx.Request) -> httpx.Response:
        if seen is not None:
            seen.append(request)
        if request.url.path.endswith("/rest/api/3/field"):
            if catalogue_status != 200:
                return httpx.Response(catalogue_status, json={})
            return httpx.Response(
                200, json=catalogue if catalogue is not None else CATALOGUE
            )
        if "/search/jql" in request.url.path:
            if issues_status != 200:
                return httpx.Response(issues_status, json={})
            return httpx.Response(200, json=issues if issues is not None else ISSUES)
        return httpx.Response(404, json={})

    return httpx.MockTransport(handler)


@pytest.fixture(autouse=True)
def _credentials(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OTS_JIRA_EMAIL", "consultant@example.com")
    monkeypatch.setenv("OTS_JIRA_API_TOKEN", "token-abc")


def _extract(**kwargs):
    return asyncio.run(
        extract_jira(
            "https://acme.atlassian.net",
            extracted_by="user-consultant",
            **kwargs,
        )
    )


def test_the_catalogue_becomes_schema_fields_with_provenance() -> None:
    doc = _extract(transport=_transport())

    assert doc.source_kind == "api"
    assert doc.source_system == "jira"
    assert doc.source_name == "https://acme.atlassian.net"
    assert doc.extracted_by == "user-consultant"
    assert doc.contract_version == "1.2"
    assert {f.field_name for f in doc.schema_fields} == {
        "priority",
        "status",
        "labels",
        "summary",
    }
    assert {f.object_name for f in doc.schema_fields} == {OBJECT_NAME}


def test_the_declared_type_is_kept() -> None:
    doc = _extract(transport=_transport())
    by_name = {f.field_name: f for f in doc.schema_fields}

    assert by_name["priority"].data_type == "priority"
    assert by_name["labels"].data_type == "array"


def test_an_object_value_contributes_its_name() -> None:
    doc = _extract(transport=_transport())
    by_name = {f.field_name: f for f in doc.schema_fields}

    assert by_name["priority"].example_value == "High"
    assert by_name["summary"].example_value == "Credit check stuck"


def test_the_newest_issue_that_has_a_value_wins() -> None:
    """The first issue's status is null, so the older one supplies it."""
    doc = _extract(transport=_transport())
    by_name = {f.field_name: f for f in doc.schema_fields}

    assert by_name["status"].example_value == "Done"


def test_a_list_value_contributes_its_first_entry() -> None:
    doc = _extract(transport=_transport())
    by_name = {f.field_name: f for f in doc.schema_fields}

    assert by_name["labels"].example_value == "billing"


def test_a_field_no_issue_filled_has_no_example() -> None:
    doc = _extract(
        transport=_transport(issues={"issues": [{"fields": {"priority": None}}]})
    )
    by_name = {f.field_name: f for f in doc.schema_fields}

    assert by_name["priority"].example_value is None
    assert by_name["status"].example_value is None


def test_no_mapping_text_reaches_the_query() -> None:
    """Jira's JQL is a constant; `fields` is a fixed selector."""
    seen: list[httpx.Request] = []
    _extract(transport=_transport(seen=seen))

    searches = [r for r in seen if "/search/jql" in r.url.path]
    assert len(searches) == 1
    assert searches[0].url.params["jql"] == "ORDER BY updated DESC"
    assert searches[0].url.params["maxResults"] == "10"


def test_a_failed_catalogue_raises_and_stores_nothing() -> None:
    with pytest.raises(ConnectorError) as caught:
        _extract(transport=_transport(catalogue_status=401))
    assert "catalogue" in str(caught.value)


def test_a_failed_issue_search_raises_and_stores_nothing() -> None:
    with pytest.raises(ConnectorError) as caught:
        _extract(transport=_transport(issues_status=400))
    assert "issue search" in str(caught.value)


def test_an_unreachable_site_raises() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("no route to host")

    with pytest.raises(ConnectorError) as caught:
        _extract(transport=httpx.MockTransport(handler))
    assert "unreachable" in str(caught.value)


def test_an_empty_catalogue_raises_rather_than_storing_nothing_useful() -> None:
    with pytest.raises(ConnectorError) as caught:
        _extract(transport=_transport(catalogue=[]))
    assert "no fields" in str(caught.value)


def test_a_long_value_is_clipped() -> None:
    doc = _extract(
        transport=_transport(issues={"issues": [{"fields": {"summary": "z" * 5000}}]})
    )
    by_name = {f.field_name: f for f in doc.schema_fields}

    assert len(by_name["summary"].example_value) == 500


def test_no_credential_reaches_the_document() -> None:
    doc = _extract(transport=_transport())
    serialised = json.dumps(doc.model_dump(by_alias=True))

    assert "token-abc" not in serialised
    assert "consultant@example.com" not in serialised


def test_a_mapping_resolves_to_the_issue_and_its_field() -> None:
    assert resolve_mapping("Priority.name") == (OBJECT_NAME, "priority")
    assert resolve_mapping("Status.name") == (OBJECT_NAME, "status")
    # A bare field name is still the field: Jira's head is the field.
    assert resolve_mapping("summary") == (OBJECT_NAME, "summary")
    assert resolve_mapping("") is None
    assert resolve_mapping("  ") is None
