"""Reading an untrusted tabular file, once, for every tabular adapter.

Four file kinds arrive as CSV and share the same refusal rules. Keeping those
rules here means two adapters cannot drift into disagreeing about what "too
big" or "a missing column" means. Each adapter keeps only its own field rules.

A refusal never echoes a cell back: the file holds a client's data and the
message reaches a screen.
"""

from __future__ import annotations

import csv
import io

MAX_FILE_BYTES = 5_000_000
MAX_CSV_ROWS = 50_000


class EvidenceFileError(Exception):
    """The file could not be read as evidence. Nothing was stored."""


def check_size(text: str, *, kind: str) -> None:
    """Refuse an oversized or empty file before parsing it."""
    size = len(text.encode("utf-8"))
    if size > MAX_FILE_BYTES:
        raise EvidenceFileError(
            f"{kind} is {size} bytes, over the {MAX_FILE_BYTES}-byte limit."
        )
    if not text.strip():
        raise EvidenceFileError(f"{kind} is empty.")


def read_csv_rows(
    csv_text: str, *, required: tuple[str, ...], kind: str
) -> list[tuple[int, dict[str, str]]]:
    """Rows as (row number, {column: value}), with the shared rules applied.

    Headers are matched lowercased and trimmed, with no alias guessing: a
    column this file kind does not name is not inferred from one that looks
    similar. Row numbers are what a person reading the file would count, so
    the header is row 1.

    Values keep their original text; only the keys are normalised. Columns
    beyond the required set are returned too, which is what the samples
    adapter needs.
    """
    check_size(csv_text, kind=kind)

    reader = csv.reader(io.StringIO(csv_text))
    try:
        header = next(reader)
    except StopIteration as exc:  # pragma: no cover - check_size catches this
        raise EvidenceFileError(f"{kind} is empty.") from exc

    columns = [column.strip().lower() for column in header]
    missing = [name for name in required if name not in columns]
    if missing:
        raise EvidenceFileError(
            f"{kind} is missing the column(s) {', '.join(missing)}. "
            f"Found: {', '.join(columns) or 'nothing'}. "
            f"It needs {', '.join(required)}."
        )

    width = len(columns)
    rows: list[tuple[int, dict[str, str]]] = []
    for position, raw in enumerate(reader):
        row_number = position + 2
        if not any(cell.strip() for cell in raw):
            continue
        if len(rows) >= MAX_CSV_ROWS:
            raise EvidenceFileError(
                f"{kind} has more than {MAX_CSV_ROWS} rows, which is the limit."
            )
        if len(raw) < width:
            raise EvidenceFileError(f"{kind} row {row_number} has too few columns.")
        rows.append((row_number, dict(zip(columns, raw))))

    if not rows:
        raise EvidenceFileError(f"{kind} has no rows after the header.")
    return rows


def required_value(
    row: dict[str, str], column: str, *, row_number: int, kind: str
) -> str:
    """A trimmed value that must be there. Refuses by row, not by content."""
    value = (row.get(column) or "").strip()
    if not value:
        raise EvidenceFileError(f"{kind} row {row_number} has a blank {column}.")
    return value
