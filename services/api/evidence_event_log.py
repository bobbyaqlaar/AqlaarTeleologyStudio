"""Event-log CSV to Evidence v1. Knows no table and no artefact.

The file comes from a client and is untrusted. The shared rules — caps,
required headers, too-few-columns, a refusal that names the row — live in
`evidence_tabular`; what stays here is what only an event log knows.

A silently dropped row would make a conformance finding wrong in a way nobody
could see, so a malformed row refuses the whole upload.
"""

from __future__ import annotations

from evidence_contract import EvidenceDocument
from evidence_event_shared import build_event_document, parse_timestamp
from evidence_tabular import EvidenceFileError, read_csv_rows, required_value

SOURCE_SYSTEM = "event_log_csv"

#: Headers an event log must carry, lowercased and trimmed before matching.
REQUIRED_HEADERS = ("case", "activity", "timestamp")

KIND = "Event log"


def parse_event_log(
    csv_text: str, *, source_name: str, extracted_by: str
) -> EvidenceDocument:
    """Parse CSV text into an Evidence v1 document.

    Rows are ordered by (case, timestamp, position in the file), so `ordinal`
    is deterministic when two events share a timestamp. Each distinct case is
    projected to an opaque `case-N` in first-seen order: the source's own case
    identifier is not carried out of this function.
    """
    rows = read_csv_rows(csv_text, required=REQUIRED_HEADERS, kind=KIND)

    observations: list[tuple[str, object, int, str]] = []
    for position, (row_number, row) in enumerate(rows):
        case_id = required_value(row, "case", row_number=row_number, kind=KIND)
        activity = required_value(row, "activity", row_number=row_number, kind=KIND)
        occurred_at = parse_timestamp(row.get("timestamp") or "")
        if occurred_at is None:
            raise EvidenceFileError(
                f"{KIND} row {row_number} has a timestamp that is not ISO 8601."
            )
        observations.append((case_id, occurred_at, position, activity))

    return build_event_document(
        observations,
        source_system=SOURCE_SYSTEM,
        source_name=source_name,
        extracted_by=extracted_by,
    )
