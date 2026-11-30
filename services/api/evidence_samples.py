"""Redacted record samples to Evidence v1.

**This module redacts nothing.** It records that whoever uploaded the file
said it was redacted, and who they were. Scanning values for identifiers and
calling the result redacted would be false assurance: a pattern match cannot
know what is sensitive in a client's data, and a label saying "redacted" that
nobody verified is worse than no label.

What it does enforce are limits that make no claim about content: a cap on
records, and a refusal — never a truncation — of a value longer than the
limit, because shortening a value silently alters the evidence.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from evidence_contract import EvidenceDocument, EvidenceSample
from evidence_tabular import EvidenceFileError, read_csv_rows, required_value

SOURCE_SYSTEM = "record_samples"

REQUIRED_HEADERS = ("object",)

KIND = "Record samples"

MAX_SAMPLE_RECORDS = 1_000
MAX_VALUE_CHARS = 2_000


def parse_record_samples(
    csv_text: str,
    *,
    source_name: str,
    extracted_by: str,
    redaction_declared: bool,
) -> EvidenceDocument:
    """Parse a sample-records CSV into an Evidence v1 document.

    `object` names what the record is; every other column becomes one of that
    record's values. The caller must pass `redaction_declared=True`, which is
    recorded as a declaration and not as a verified fact.
    """
    if not redaction_declared:
        raise EvidenceFileError(
            "Record samples are only stored when the upload declares they are "
            "redacted. Nothing was stored."
        )

    rows = read_csv_rows(csv_text, required=REQUIRED_HEADERS, kind=KIND)
    if len(rows) > MAX_SAMPLE_RECORDS:
        raise EvidenceFileError(
            f"{KIND} has {len(rows)} records, over the "
            f"{MAX_SAMPLE_RECORDS}-record limit."
        )

    samples: list[EvidenceSample] = []
    for ordinal, (row_number, row) in enumerate(rows):
        object_name = required_value(row, "object", row_number=row_number, kind=KIND)
        values: dict[str, str] = {}
        for column, value in row.items():
            if column == "object":
                continue
            text = (value or "").strip()
            if not text:
                continue
            if len(text) > MAX_VALUE_CHARS:
                raise EvidenceFileError(
                    f"{KIND} row {row_number} has a {column} longer than "
                    f"{MAX_VALUE_CHARS} characters."
                )
            values[column] = text
        samples.append(
            EvidenceSample(object_name=object_name, ordinal=ordinal, values=values)
        )

    return EvidenceDocument(
        source_kind="file",
        source_system=SOURCE_SYSTEM,
        source_name=source_name,
        extract_id=f"extract-{uuid.uuid4().hex[:12]}",
        extracted_at=datetime.now(timezone.utc).isoformat(),
        extracted_by=extracted_by,
        redaction="declared_by_uploader",
        samples=samples,
    )
