"""Event-log CSV to Evidence v1. Knows no table and no artefact.

The file comes from a client and is untrusted, so this module is strict on
purpose: required headers, capped size, and a refusal that names the row
rather than a repair that invents a value. A silently dropped row would make
a conformance finding wrong in a way nobody could see.
"""

from __future__ import annotations

import csv
import io
import uuid
from datetime import datetime, timezone

from evidence_contract import EvidenceDocument, EvidenceEvent

SOURCE_SYSTEM = "event_log_csv"

#: Headers an event log must carry, lowercased and trimmed before matching.
REQUIRED_HEADERS = ("case", "activity", "timestamp")

MAX_CSV_BYTES = 5_000_000
MAX_CSV_ROWS = 50_000


class EventLogError(Exception):
    """The file could not be read as an event log. Nothing was stored."""


def _parse_timestamp(raw: str) -> datetime | None:
    """ISO 8601, with `Z` accepted. Returns None when it is not a timestamp."""
    text = raw.strip()
    if not text:
        return None
    if text.endswith(("Z", "z")):
        text = f"{text[:-1]}+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed


def _header_index(header: list[str]) -> dict[str, int]:
    normalised = [column.strip().lower() for column in header]
    missing = [name for name in REQUIRED_HEADERS if name not in normalised]
    if missing:
        raise EventLogError(
            "Event log is missing the column(s) "
            f"{', '.join(missing)}. Found: {', '.join(normalised) or 'nothing'}. "
            "An event log needs case, activity and timestamp."
        )
    return {name: normalised.index(name) for name in REQUIRED_HEADERS}


def parse_event_log(
    csv_text: str, *, source_name: str, extracted_by: str
) -> EvidenceDocument:
    """Parse CSV text into an Evidence v1 document.

    Rows are ordered by (case, timestamp, position in the file), so `ordinal`
    is deterministic when two events share a timestamp. Each distinct case is
    projected to an opaque `case-N` in first-seen order: the source's own case
    identifier is not carried out of this function.
    """
    size = len(csv_text.encode("utf-8"))
    if size > MAX_CSV_BYTES:
        raise EventLogError(
            f"Event log is {size} bytes, over the {MAX_CSV_BYTES}-byte limit."
        )
    if not csv_text.strip():
        raise EventLogError("Event log is empty.")

    reader = csv.reader(io.StringIO(csv_text))
    try:
        header = next(reader)
    except StopIteration as exc:  # pragma: no cover - guarded by the check above
        raise EventLogError("Event log is empty.") from exc

    index = _header_index(header)
    case_column = index["case"]
    activity_column = index["activity"]
    timestamp_column = index["timestamp"]

    # (case id, timestamp, file position, activity) before ordering.
    rows: list[tuple[str, datetime, int, str]] = []
    for position, row in enumerate(reader):
        # Row 1 is the header, so a data row's number to a reader is +2.
        row_number = position + 2
        if not any(cell.strip() for cell in row):
            continue
        if len(rows) >= MAX_CSV_ROWS:
            raise EventLogError(
                f"Event log has more than {MAX_CSV_ROWS} rows, which is the limit."
            )
        if len(row) <= max(case_column, activity_column, timestamp_column):
            raise EventLogError(f"Event log row {row_number} has too few columns.")

        case_id = row[case_column].strip()
        activity = row[activity_column].strip()
        occurred_at = _parse_timestamp(row[timestamp_column])

        # Refusals never echo a cell back: the file may hold client data.
        if not case_id:
            raise EventLogError(f"Event log row {row_number} has a blank case.")
        if not activity:
            raise EventLogError(f"Event log row {row_number} has a blank activity.")
        if occurred_at is None:
            raise EventLogError(
                f"Event log row {row_number} has a timestamp that is not ISO 8601."
            )
        rows.append((case_id, occurred_at, position, activity))

    if not rows:
        raise EventLogError("Event log has no rows after the header.")

    case_keys: dict[str, str] = {}
    for case_id, _, _, _ in rows:
        if case_id not in case_keys:
            case_keys[case_id] = f"case-{len(case_keys) + 1}"

    rows.sort(key=lambda item: (case_keys[item[0]], item[1], item[2]))

    events: list[EvidenceEvent] = []
    ordinals: dict[str, int] = {}
    for case_id, occurred_at, _, activity in rows:
        case_key = case_keys[case_id]
        ordinal = ordinals.get(case_key, 0)
        ordinals[case_key] = ordinal + 1
        events.append(
            EvidenceEvent(
                case_key=case_key,
                activity=activity,
                occurred_at=occurred_at.isoformat(),
                ordinal=ordinal,
            )
        )

    return EvidenceDocument(
        source_kind="file",
        source_system=SOURCE_SYSTEM,
        source_name=source_name,
        extract_id=f"extract-{uuid.uuid4().hex[:12]}",
        extracted_at=datetime.now(timezone.utc).isoformat(),
        extracted_by=extracted_by,
        events=events,
    )
