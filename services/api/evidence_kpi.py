"""A KPI export to Evidence v1 metrics.

Read as CSV. `openpyxl` is not a dependency, so a spreadsheet is exported
first — a real limitation, recorded in the slice review rather than implied
away.

Nothing here matches a metric to a goal: the teleology row holds free text,
with no measure carrying a name, a unit or a target, so that is semantic work
on prose and belongs with the matcher slice.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from evidence_contract import EvidenceDocument, EvidenceMetric
from evidence_event_shared import parse_timestamp
from evidence_tabular import EvidenceFileError, read_csv_rows, required_value

SOURCE_SYSTEM = "kpi_export"

REQUIRED_HEADERS = ("metric", "value")

KIND = "KPI export"


def _optional_period(
    row: dict[str, str], column: str, *, row_number: int
) -> str | None:
    """An ISO date if the column is filled. A filled-but-unreadable one is a
    refusal, not a silent drop: a period nobody can read is not a period."""
    raw = (row.get(column) or "").strip()
    if not raw:
        return None
    parsed = parse_timestamp(raw)
    if parsed is None:
        raise EvidenceFileError(
            f"{KIND} row {row_number} has a {column} that is not ISO 8601."
        )
    return parsed.isoformat()


def parse_kpi_export(
    csv_text: str, *, source_name: str, extracted_by: str
) -> EvidenceDocument:
    """Parse a KPI CSV into an Evidence v1 document.

    `metric` and `value` are required; `unit`, `period_start` and `period_end`
    are read when present. A value that is not a number refuses the upload and
    names the row.
    """
    rows = read_csv_rows(csv_text, required=REQUIRED_HEADERS, kind=KIND)

    metrics: list[EvidenceMetric] = []
    for row_number, row in rows:
        name = required_value(row, "metric", row_number=row_number, kind=KIND)
        raw_value = required_value(row, "value", row_number=row_number, kind=KIND)
        try:
            value = float(raw_value)
        except ValueError as exc:
            raise EvidenceFileError(
                f"{KIND} row {row_number} has a value that is not a number."
            ) from exc
        metrics.append(
            EvidenceMetric(
                name=name,
                value=value,
                unit=(row.get("unit") or "").strip() or None,
                period_start=_optional_period(
                    row, "period_start", row_number=row_number
                ),
                period_end=_optional_period(row, "period_end", row_number=row_number),
            )
        )

    return EvidenceDocument(
        source_kind="file",
        source_system=SOURCE_SYSTEM,
        source_name=source_name,
        extract_id=f"extract-{uuid.uuid4().hex[:12]}",
        extracted_at=datetime.now(timezone.utc).isoformat(),
        extracted_by=extracted_by,
        metrics=metrics,
    )
