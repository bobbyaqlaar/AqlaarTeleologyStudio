"""The event-log adapter refuses what it cannot read, and invents nothing.

PB-096 slice 1. The CSV is untrusted: headers must match, bytes and rows are
capped, and a malformed row refuses the upload instead of being repaired or
dropped. Real case identifiers never leave the adapter.
"""

from __future__ import annotations

import pytest

from evidence_contract import EVIDENCE_CONTRACT_VERSION
from evidence_event_log import parse_event_log
from evidence_tabular import MAX_CSV_ROWS, MAX_FILE_BYTES, EvidenceFileError

GOOD = """case,activity,timestamp
ORD-1001,Receive order,2026-11-01T09:00:00Z
ORD-1001,Check credit,2026-11-01T09:30:00Z
ORD-1002,Receive order,2026-11-02T08:00:00Z
"""


def _parse(csv_text: str, **kwargs):
    return parse_event_log(
        csv_text,
        source_name=kwargs.get("source_name", "acme-o2c.csv"),
        extracted_by=kwargs.get("extracted_by", "user-consultant"),
    )


def test_a_good_log_becomes_a_document_with_provenance() -> None:
    doc = _parse(GOOD)

    assert doc.contract_version == EVIDENCE_CONTRACT_VERSION
    assert doc.source_kind == "file"
    assert doc.source_system == "event_log_csv"
    assert doc.source_name == "acme-o2c.csv"
    assert doc.extracted_by == "user-consultant"
    assert doc.extract_id
    assert doc.extracted_at
    assert len(doc.events) == 3


def test_the_activities_are_kept_as_written() -> None:
    doc = _parse(GOOD)
    assert [event.activity for event in doc.events] == [
        "Receive order",
        "Check credit",
        "Receive order",
    ]


def test_a_real_case_id_is_not_stored() -> None:
    doc = _parse(GOOD)
    keys = [event.case_key for event in doc.events]

    assert keys == ["case-1", "case-1", "case-2"]
    for event in doc.events:
        assert "ORD-" not in event.case_key


def test_an_ordinal_counts_within_the_case() -> None:
    doc = _parse(GOOD)
    by_case: dict[str, list[int]] = {}
    for event in doc.events:
        by_case.setdefault(event.case_key, []).append(event.ordinal)

    assert by_case == {"case-1": [0, 1], "case-2": [0]}


def test_equal_timestamps_keep_the_order_of_the_file() -> None:
    doc = _parse(
        "case,activity,timestamp\n"
        "A,First,2026-11-01T09:00:00Z\n"
        "A,Second,2026-11-01T09:00:00Z\n"
    )
    assert [event.activity for event in doc.events] == ["First", "Second"]
    assert [event.ordinal for event in doc.events] == [0, 1]


def test_rows_out_of_order_are_sorted_within_the_case() -> None:
    doc = _parse(
        "case,activity,timestamp\n"
        "A,Later,2026-11-01T10:00:00Z\n"
        "A,Earlier,2026-11-01T09:00:00Z\n"
    )
    assert [event.activity for event in doc.events] == ["Earlier", "Later"]


def test_headers_are_matched_case_insensitively_after_trimming() -> None:
    doc = _parse(" Case , ACTIVITY ,Timestamp\nA,Do it,2026-11-01T09:00:00Z\n")
    assert len(doc.events) == 1


def test_a_missing_header_names_what_was_missing_and_what_was_found() -> None:
    with pytest.raises(EvidenceFileError) as caught:
        _parse("case,step,when\nA,Do it,2026-11-01T09:00:00Z\n")

    message = str(caught.value)
    assert "activity" in message
    assert "timestamp" in message
    assert "step" in message


def test_an_empty_file_is_refused() -> None:
    with pytest.raises(EvidenceFileError):
        _parse("")


def test_a_header_only_file_is_refused() -> None:
    with pytest.raises(EvidenceFileError) as caught:
        _parse("case,activity,timestamp\n")
    assert "no rows" in str(caught.value).lower()


def test_a_blank_activity_refuses_the_upload_and_names_the_row() -> None:
    with pytest.raises(EvidenceFileError) as caught:
        _parse(
            "case,activity,timestamp\n"
            "A,Receive order,2026-11-01T09:00:00Z\n"
            "A,   ,2026-11-01T09:30:00Z\n"
        )
    message = str(caught.value)
    assert "row 3" in message
    assert "activity" in message


def test_a_blank_case_refuses_the_upload_and_names_the_row() -> None:
    with pytest.raises(EvidenceFileError) as caught:
        _parse("case,activity,timestamp\n,Receive order,2026-11-01T09:00:00Z\n")
    assert "row 2" in str(caught.value)


def test_an_unparseable_timestamp_refuses_the_upload_and_names_the_row() -> None:
    with pytest.raises(EvidenceFileError) as caught:
        _parse("case,activity,timestamp\nA,Receive order,last Tuesday\n")
    message = str(caught.value)
    assert "row 2" in message
    assert "timestamp" in message


def test_too_many_bytes_is_refused_with_the_limit() -> None:
    header = "case,activity,timestamp\n"
    row = "A,Receive order,2026-11-01T09:00:00Z\n"
    oversized = header + row * (MAX_FILE_BYTES // len(row) + 2)

    with pytest.raises(EvidenceFileError) as caught:
        _parse(oversized)
    assert str(MAX_FILE_BYTES) in str(caught.value)


def test_too_many_rows_is_refused_with_the_limit() -> None:
    rows = "\n".join(
        f"A,Step {n},2026-11-01T09:00:00Z" for n in range(MAX_CSV_ROWS + 1)
    )
    with pytest.raises(EvidenceFileError) as caught:
        _parse(f"case,activity,timestamp\n{rows}\n")
    assert str(MAX_CSV_ROWS) in str(caught.value)


def test_a_refusal_carries_no_file_content() -> None:
    """An error message is shown to a user; it should not echo the row back."""
    with pytest.raises(EvidenceFileError) as caught:
        _parse("case,activity,timestamp\nORD-SECRET-9,  ,2026-11-01T09:00:00Z\n")
    assert "ORD-SECRET-9" not in str(caught.value)


def test_distinct_activities_are_reported_in_the_summary() -> None:
    doc = _parse(GOOD)
    assert doc.summary() == {
        "cases": 2,
        "events": 3,
        "activities": 2,
    }
