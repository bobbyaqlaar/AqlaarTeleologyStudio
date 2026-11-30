"""What every event-log adapter does once its own format is parsed.

CSV and XES disagree about syntax and about nothing else: both yield (case,
timestamp, position, activity) and both must order, anonymise and stamp the
result the same way. Keeping that here is what lets XES reuse slice 1's
storage and its conformance matcher without touching either.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from evidence_contract import EvidenceDocument, EvidenceEvent

#: (case id from the source, when, position in the file, activity label)
Observation = tuple[str, datetime, int, str]


def parse_timestamp(raw: str) -> datetime | None:
    """ISO 8601, with `Z` accepted. None when it is not a timestamp."""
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


def build_event_document(
    observations: list[Observation],
    *,
    source_system: str,
    source_name: str,
    extracted_by: str,
) -> EvidenceDocument:
    """Order, anonymise and stamp a parsed event log.

    Ordered by (case, timestamp, position in the file), so `ordinal` is
    deterministic when two events share a timestamp. Each distinct case
    becomes an opaque `case-N` in first-seen order: conformance needs the
    grouping and the order within a case, not the identity, and a client's
    case id is usually an order, ticket or customer number.
    """
    case_keys: dict[str, str] = {}
    for case_id, _, _, _ in observations:
        if case_id not in case_keys:
            case_keys[case_id] = f"case-{len(case_keys) + 1}"

    ordered = sorted(
        observations, key=lambda item: (case_keys[item[0]], item[1], item[2])
    )

    events: list[EvidenceEvent] = []
    ordinals: dict[str, int] = {}
    for case_id, occurred_at, _, activity in ordered:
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
        source_system=source_system,
        source_name=source_name,
        extract_id=f"extract-{uuid.uuid4().hex[:12]}",
        extracted_at=datetime.now(timezone.utc).isoformat(),
        extracted_by=extracted_by,
        events=events,
    )
