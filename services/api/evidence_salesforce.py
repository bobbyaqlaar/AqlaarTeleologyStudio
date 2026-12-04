"""Salesforce as an evidence adapter: discover the schema, then sample it.

This is the allowlist D-16 asked for. Discovery returns the object and field
names the org actually has, and the SOQL is built only from those names — a
mapping string never reaches a query. `_is_sf_identifier` stays as a second
line of defence, not as the only one.

No credential leaves `connector_clients`, and none is recorded on a snapshot.
"""

from __future__ import annotations

import re

import httpx

from connector_clients import SF_API_VERSION, TIMEOUT, ConnectorError, _sf_token
from evidence_api_extract import build_api_document, clip_example
from evidence_contract import EvidenceDocument, EvidenceSchemaField

SOURCE_SYSTEM = "salesforce"

# A Salesforce object or field name: a letter, then letters, digits or
# underscores, up to the platform's 80-character limit.
_SF_IDENTIFIER_RE = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,79}")

#: Objects an engagement's mappings actually talk about today. Discovering
#: every object in an org is a large read for no gain here, so the extract is
#: scoped and the scope is visible.
DEFAULT_OBJECTS = ("Opportunity", "Account", "Order", "Case")

#: Fields to sample per object. One query per object, not per field.
MAX_FIELDS_PER_OBJECT = 40


def is_sf_identifier(name: str) -> bool:
    """True for a bare Salesforce object or field name."""
    return _SF_IDENTIFIER_RE.fullmatch(name) is not None


async def _describe(
    client: httpx.AsyncClient, base: str, token: str, object_name: str
) -> list[dict]:
    """The object's fields, or an empty list when the org does not have it."""
    response = await client.get(
        f"{base}/services/data/{SF_API_VERSION}/sobjects/{object_name}/describe",
        headers={"Authorization": f"Bearer {token}"},
    )
    if response.status_code != 200:
        return []
    fields = response.json().get("fields", [])
    return [field for field in fields if isinstance(field, dict)]


async def _sample_row(
    client: httpx.AsyncClient,
    base: str,
    token: str,
    object_name: str,
    field_names: list[str],
) -> dict:
    """The most recently modified record's values for those fields.

    Every name here came from `describe`, so the query text is built from the
    org's own vocabulary. The identifier check is belt to that braces.
    """
    safe = [name for name in field_names if is_sf_identifier(name)]
    if not safe or not is_sf_identifier(object_name):
        return {}
    selected = ", ".join(safe[:MAX_FIELDS_PER_OBJECT])
    soql = (
        f"SELECT {selected} FROM {object_name} ORDER BY LastModifiedDate DESC LIMIT 1"
    )
    response = await client.get(
        f"{base}/services/data/{SF_API_VERSION}/query",
        params={"q": soql},
        headers={"Authorization": f"Bearer {token}"},
    )
    if response.status_code != 200:
        return {}
    records = response.json().get("records", [])
    return records[0] if records and isinstance(records[0], dict) else {}


async def extract_salesforce(
    instance_url: str,
    *,
    extracted_by: str,
    objects: tuple[str, ...] = DEFAULT_OBJECTS,
    transport: httpx.AsyncBaseTransport | None = None,
) -> EvidenceDocument:
    """Discover the schema of `objects` and sample one record of each.

    Raises ConnectorError when the org cannot be reached, so the caller
    stores nothing rather than storing a half-read schema.
    """
    token = await _sf_token(instance_url, transport=transport)
    base = instance_url.rstrip("/")

    fields: list[EvidenceSchemaField] = []
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT, transport=transport) as client:
            for object_name in objects:
                described = await _describe(client, base, token, object_name)
                if not described:
                    continue
                names = [
                    str(field.get("name") or "")
                    for field in described
                    if field.get("name")
                ]
                sample = await _sample_row(client, base, token, object_name, names)
                for field in described:
                    name = str(field.get("name") or "")
                    if not name:
                        continue
                    reference = field.get("referenceTo") or []
                    fields.append(
                        EvidenceSchemaField(
                            object_name=object_name,
                            field_name=name,
                            data_type=str(field.get("type") or "") or None,
                            nullable=(
                                bool(field.get("nillable"))
                                if "nillable" in field
                                else None
                            ),
                            relates_to=(
                                str(reference[0])
                                if isinstance(reference, list) and reference
                                else None
                            ),
                            example_value=clip_example(sample.get(name)),
                        )
                    )
    except httpx.HTTPError as exc:
        raise ConnectorError(f"Salesforce unreachable: {exc}") from exc

    if not fields:
        raise ConnectorError(
            "Salesforce returned no schema for "
            f"{', '.join(objects)} — nothing was stored."
        )

    return build_api_document(
        fields,
        source_system=SOURCE_SYSTEM,
        source_name=instance_url,
        extracted_by=extracted_by,
    )


def resolve_mapping(source_field: str) -> tuple[str, str] | None:
    """`Opportunity.StageName` -> ("opportunity", "stagename").

    The convention is the connector's own, so it is resolved here rather than
    in a router guessing per connector. None when the string is not
    `Object.Field`.
    """
    object_name, _, field_name = source_field.strip().partition(".")
    if not object_name.strip() or not field_name.strip():
        return None
    return (object_name.strip().lower(), field_name.strip().lower())
