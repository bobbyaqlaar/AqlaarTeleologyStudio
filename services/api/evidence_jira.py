"""Jira as an evidence adapter: the field catalogue, then example values.

Jira's object is `issue`, which is what its mapping strings already assume
(`Priority.name` means the issue's priority). The JQL is a constant, so no
mapping text reaches a query here either.

No credential leaves `connector_clients`, and none is recorded on a snapshot.
"""

from __future__ import annotations

import httpx

from connector_clients import TIMEOUT, ConnectorError, _jira_auth
from evidence_api_extract import build_api_document, clip_example
from evidence_contract import EvidenceDocument, EvidenceSchemaField

SOURCE_SYSTEM = "jira"

#: One object: a Jira issue. Mapping strings are read against its fields.
OBJECT_NAME = "issue"

#: Issues read to find an example value. The newest that has one wins, which
#: is how the retired sampler behaved.
ISSUE_SAMPLE_SIZE = 10


def _example_for(field_id: str, issues: list[dict]) -> str | None:
    """The newest non-empty value of this field across the sampled issues.

    A Jira field value is often an object (`{"name": "High"}`); its `name` is
    what a consultant means by the value.
    """
    for issue in issues:
        values = issue.get("fields") or {}
        if not isinstance(values, dict):
            continue
        value = values.get(field_id)
        if isinstance(value, dict):
            value = value.get("name") or value.get("value")
        if isinstance(value, list):
            value = value[0] if value else None
            if isinstance(value, dict):
                value = value.get("name") or value.get("value")
        example = clip_example(value)
        if example is not None:
            return example
    return None


async def extract_jira(
    instance_url: str,
    *,
    extracted_by: str,
    transport: httpx.AsyncBaseTransport | None = None,
) -> EvidenceDocument:
    """Discover the issue field catalogue and sample example values.

    Raises ConnectorError when the site cannot be reached, so the caller
    stores nothing rather than a half-read catalogue.
    """
    base = instance_url.rstrip("/")
    auth = _jira_auth()

    try:
        async with httpx.AsyncClient(timeout=TIMEOUT, transport=transport) as client:
            catalogue = await client.get(f"{base}/rest/api/3/field", auth=auth)
            if catalogue.status_code != 200:
                raise ConnectorError(
                    f"Jira field catalogue failed (HTTP {catalogue.status_code})."
                )
            issues_response = await client.get(
                f"{base}/rest/api/3/search/jql",
                params={
                    "jql": "ORDER BY updated DESC",
                    "maxResults": str(ISSUE_SAMPLE_SIZE),
                    "fields": "*all",
                },
                auth=auth,
            )
            if issues_response.status_code != 200:
                raise ConnectorError(
                    f"Jira issue search failed (HTTP {issues_response.status_code})."
                )
    except httpx.HTTPError as exc:
        raise ConnectorError(f"Jira unreachable: {exc}") from exc

    described = [item for item in catalogue.json() if isinstance(item, dict)]
    issues = [
        item
        for item in (issues_response.json().get("issues") or [])
        if isinstance(item, dict)
    ]

    fields: list[EvidenceSchemaField] = []
    for item in described:
        field_id = str(item.get("id") or "")
        if not field_id:
            continue
        schema = item.get("schema") or {}
        fields.append(
            EvidenceSchemaField(
                object_name=OBJECT_NAME,
                field_name=field_id,
                data_type=(
                    str(schema.get("type")) if isinstance(schema, dict) else None
                )
                or None,
                nullable=None,
                relates_to=None,
                example_value=_example_for(field_id, issues),
            )
        )

    if not fields:
        raise ConnectorError("Jira returned no fields — nothing was stored.")

    return build_api_document(
        fields,
        source_system=SOURCE_SYSTEM,
        source_name=instance_url,
        extracted_by=extracted_by,
    )


def resolve_mapping(source_field: str) -> tuple[str, str] | None:
    """`Priority.name` -> ("issue", "priority").

    A Jira mapping names the issue field and then a property of it, which is
    how the retired sampler read it too: the head is the field, lowercased to
    the field id, and the tail selected a property of the value.
    """
    head, _, _tail = source_field.strip().partition(".")
    field_id = head.strip().lower()
    if not field_id:
        return None
    return (OBJECT_NAME, field_id)
