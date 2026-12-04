"""What both API adapters share: stamping, caps, and the value guard.

An adapter knows one system. What it must not get to choose is how provenance
is written or how much of a client's data it may bring back, so that lives
here and the two adapters cannot drift apart on it.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from evidence_contract import EvidenceDocument, EvidenceSchemaField

#: A sampled value is a client's data. Long text is not more informative as
#: evidence and is more to hold, so it is cut here, where the cut is visible,
#: rather than at the database.
MAX_EXAMPLE_CHARS = 500

#: An upper bound on how much of a system's schema one extract carries.
MAX_SCHEMA_FIELDS = 5_000


def clip_example(value: object) -> str | None:
    """One observed value as text, or None when nothing was observed.

    An empty string is None: "the field was there and blank" is not an
    example, and storing `""` would read as one.
    """
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    if len(text) > MAX_EXAMPLE_CHARS:
        return text[:MAX_EXAMPLE_CHARS]
    return text


def build_api_document(
    fields: list[EvidenceSchemaField],
    *,
    source_system: str,
    source_name: str,
    extracted_by: str,
) -> EvidenceDocument:
    """Stamp a discovered schema as an Evidence v1 document.

    `source_name` is the instance the extract came from, which is the
    provenance that matters for an API: the same query against another org is
    different evidence. No credential is recorded.
    """
    return EvidenceDocument(
        source_kind="api",
        source_system=source_system,
        source_name=source_name,
        extract_id=f"extract-{uuid.uuid4().hex[:12]}",
        extracted_at=datetime.now(timezone.utc).isoformat(),
        extracted_by=extracted_by,
        schema_fields=fields[:MAX_SCHEMA_FIELDS],
    )
