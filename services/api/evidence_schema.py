"""A data-dictionary export to Evidence v1 schema fields.

What objects and fields the client's system actually has. Matching these to
ontology classes and properties needs graph reads and the semantic layer, so
this adapter only records what the export says.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from evidence_contract import EvidenceDocument, EvidenceSchemaField
from evidence_tabular import EvidenceFileError, read_csv_rows, required_value

SOURCE_SYSTEM = "schema_export"

REQUIRED_HEADERS = ("object", "field")

KIND = "Schema export"

_TRUE = {"true", "yes", "y", "1"}
_FALSE = {"false", "no", "n", "0"}


def _optional_nullable(row: dict[str, str], *, row_number: int) -> bool | None:
    """True, false, or None when the column is blank or absent.

    A filled value that is neither refuses the upload. Guessing would turn an
    unreadable cell into a claim about the client's schema.
    """
    raw = (row.get("nullable") or "").strip().lower()
    if not raw:
        return None
    if raw in _TRUE:
        return True
    if raw in _FALSE:
        return False
    raise EvidenceFileError(
        f"{KIND} row {row_number} has a nullable that is not true or false."
    )


def parse_schema_export(
    csv_text: str, *, source_name: str, extracted_by: str
) -> EvidenceDocument:
    """Parse a data-dictionary CSV into an Evidence v1 document.

    `object` and `field` are required; `type`, `nullable` and `relates_to` are
    read when present.
    """
    rows = read_csv_rows(csv_text, required=REQUIRED_HEADERS, kind=KIND)

    fields: list[EvidenceSchemaField] = []
    for row_number, row in rows:
        fields.append(
            EvidenceSchemaField(
                object_name=required_value(
                    row, "object", row_number=row_number, kind=KIND
                ),
                field_name=required_value(
                    row, "field", row_number=row_number, kind=KIND
                ),
                data_type=(row.get("type") or "").strip() or None,
                nullable=_optional_nullable(row, row_number=row_number),
                relates_to=(row.get("relates_to") or "").strip() or None,
            )
        )

    return EvidenceDocument(
        source_kind="file",
        source_system=SOURCE_SYSTEM,
        source_name=source_name,
        extract_id=f"extract-{uuid.uuid4().hex[:12]}",
        extracted_at=datetime.now(timezone.utc).isoformat(),
        extracted_by=extracted_by,
        schema_fields=fields,
    )
