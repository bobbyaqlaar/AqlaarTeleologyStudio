"""The shared tabular reader, and the three adapters built on it.

PB-096 slice 2. The caps and header rules are tested once, here, rather than
four times over; each adapter is tested for its own field rules.
"""

from __future__ import annotations

import pytest

from evidence_kpi import parse_kpi_export
from evidence_samples import MAX_SAMPLE_RECORDS, MAX_VALUE_CHARS, parse_record_samples
from evidence_schema import parse_schema_export
from evidence_tabular import (
    MAX_CSV_ROWS,
    MAX_FILE_BYTES,
    EvidenceFileError,
    read_csv_rows,
)

# --- the shared reader ------------------------------------------------------


def _read(text: str, required=("a", "b")):
    return read_csv_rows(text, required=required, kind="Test file")


def test_rows_come_back_with_their_row_number() -> None:
    rows = _read("a,b\n1,2\n3,4\n")
    assert [number for number, _ in rows] == [2, 3]
    assert [row["a"] for _, row in rows] == ["1", "3"]


def test_headers_are_normalised_but_values_are_not() -> None:
    rows = _read(" A , B \n  kept  ,2\n")
    assert rows[0][1]["a"] == "  kept  "


def test_a_blank_line_is_skipped_not_refused() -> None:
    rows = _read("a,b\n1,2\n\n3,4\n")
    assert len(rows) == 2


def test_extra_columns_are_returned() -> None:
    rows = _read("a,b,extra\n1,2,3\n")
    assert rows[0][1]["extra"] == "3"


def test_a_missing_header_names_what_was_missing_and_found() -> None:
    with pytest.raises(EvidenceFileError) as caught:
        _read("a,c\n1,2\n")
    message = str(caught.value)
    assert "b" in message
    assert "c" in message


def test_a_short_row_is_refused_by_number() -> None:
    with pytest.raises(EvidenceFileError) as caught:
        _read("a,b\n1\n")
    assert "row 2" in str(caught.value)


def test_an_empty_file_is_refused() -> None:
    with pytest.raises(EvidenceFileError):
        _read("")


def test_a_header_only_file_is_refused() -> None:
    with pytest.raises(EvidenceFileError) as caught:
        _read("a,b\n")
    assert "no rows" in str(caught.value).lower()


def test_too_many_bytes_is_refused_with_the_limit() -> None:
    row = "1,2\n"
    with pytest.raises(EvidenceFileError) as caught:
        _read("a,b\n" + row * (MAX_FILE_BYTES // len(row) + 2))
    assert str(MAX_FILE_BYTES) in str(caught.value)


def test_too_many_rows_is_refused_with_the_limit() -> None:
    body = "\n".join("1,2" for _ in range(MAX_CSV_ROWS + 1))
    with pytest.raises(EvidenceFileError) as caught:
        _read(f"a,b\n{body}\n")
    assert str(MAX_CSV_ROWS) in str(caught.value)


# --- KPI export -------------------------------------------------------------

KPI = """metric,value,unit,period_start,period_end
Order cycle time,4.2,days,2026-10-01T00:00:00Z,2026-10-31T00:00:00Z
Credit check rework,0,percent,,
"""


def _kpi(text: str):
    return parse_kpi_export(text, source_name="kpi.csv", extracted_by="user-consultant")


def test_a_kpi_export_becomes_metrics() -> None:
    doc = _kpi(KPI)
    assert doc.source_system == "kpi_export"
    assert [m.name for m in doc.metrics] == ["Order cycle time", "Credit check rework"]
    assert doc.metrics[0].value == 4.2
    assert doc.metrics[0].unit == "days"
    assert doc.metrics[0].period_start.startswith("2026-10-01")
    assert doc.summary() == {"metrics": 2}


def test_a_measured_zero_is_kept() -> None:
    doc = _kpi(KPI)
    assert doc.metrics[1].value == 0.0


def test_a_blank_period_is_none_not_a_guess() -> None:
    doc = _kpi(KPI)
    assert doc.metrics[1].period_start is None
    assert doc.metrics[1].period_end is None


def test_a_value_that_is_not_a_number_is_refused_by_row() -> None:
    with pytest.raises(EvidenceFileError) as caught:
        _kpi("metric,value\nOrder cycle time,about four\n")
    message = str(caught.value)
    assert "row 2" in message
    assert "not a number" in message


def test_a_filled_but_unreadable_period_is_refused() -> None:
    with pytest.raises(EvidenceFileError) as caught:
        _kpi("metric,value,period_start\nX,1,last October\n")
    assert "row 2" in str(caught.value)


def test_a_blank_metric_name_is_refused_by_row() -> None:
    with pytest.raises(EvidenceFileError) as caught:
        _kpi("metric,value\n  ,4.2\n")
    assert "row 2" in str(caught.value)


def test_a_kpi_export_has_no_event_section() -> None:
    doc = _kpi(KPI)
    assert doc.events == []
    assert doc.activities() == []


# --- schema export ----------------------------------------------------------

SCHEMA = """object,field,type,nullable,relates_to
Order,Id,string,false,
Order,CustomerId,string,false,Customer
Order,Note,text,true,
"""


def _schema(text: str):
    return parse_schema_export(
        text, source_name="dictionary.csv", extracted_by="user-consultant"
    )


def test_a_schema_export_becomes_fields() -> None:
    doc = _schema(SCHEMA)
    assert doc.source_system == "schema_export"
    assert len(doc.schema_fields) == 3
    assert doc.summary() == {"objects": 1, "fields": 3}


def test_nullable_is_read_as_a_boolean() -> None:
    doc = _schema(SCHEMA)
    assert [f.nullable for f in doc.schema_fields] == [False, False, True]


def test_a_relationship_is_kept() -> None:
    doc = _schema(SCHEMA)
    assert doc.schema_fields[1].relates_to == "Customer"
    assert doc.schema_fields[0].relates_to is None


def test_a_blank_nullable_is_none_not_false() -> None:
    doc = _schema("object,field,nullable\nOrder,Id,\n")
    assert doc.schema_fields[0].nullable is None


def test_an_unreadable_nullable_is_refused_rather_than_guessed() -> None:
    with pytest.raises(EvidenceFileError) as caught:
        _schema("object,field,nullable\nOrder,Id,sometimes\n")
    message = str(caught.value)
    assert "row 2" in message
    assert "true or false" in message


def test_a_blank_object_or_field_is_refused_by_row() -> None:
    with pytest.raises(EvidenceFileError) as caught:
        _schema("object,field\n,Id\n")
    assert "row 2" in str(caught.value)


# --- record samples ---------------------------------------------------------

SAMPLES = """object,status,amount
Order,Closed Won,1200
Order,Open,340
"""


def _samples(text: str, declared: bool = True):
    return parse_record_samples(
        text,
        source_name="samples.csv",
        extracted_by="user-consultant",
        redaction_declared=declared,
    )


def test_samples_become_records_with_their_values() -> None:
    doc = _samples(SAMPLES)
    assert doc.source_system == "record_samples"
    assert [s.object_name for s in doc.samples] == ["Order", "Order"]
    assert doc.samples[0].values == {"status": "Closed Won", "amount": "1200"}
    assert [s.ordinal for s in doc.samples] == [0, 1]
    assert doc.summary() == {"samples": 2}


def test_the_redaction_claim_is_recorded_as_declared() -> None:
    doc = _samples(SAMPLES)
    assert doc.redaction == "declared_by_uploader"


def test_without_the_declaration_nothing_is_parsed() -> None:
    with pytest.raises(EvidenceFileError) as caught:
        _samples(SAMPLES, declared=False)
    assert "redacted" in str(caught.value)


def test_a_blank_value_is_left_out_rather_than_stored_empty() -> None:
    doc = _samples("object,status,amount\nOrder,,340\n")
    assert doc.samples[0].values == {"amount": "340"}


def test_an_overlong_value_is_refused_not_truncated() -> None:
    long_value = "x" * (MAX_VALUE_CHARS + 1)
    with pytest.raises(EvidenceFileError) as caught:
        _samples(f"object,note\nOrder,{long_value}\n")
    message = str(caught.value)
    assert "row 2" in message
    assert str(MAX_VALUE_CHARS) in message
    assert long_value not in message


def test_too_many_records_is_refused_with_the_limit() -> None:
    body = "\n".join("Order,Open" for _ in range(MAX_SAMPLE_RECORDS + 1))
    with pytest.raises(EvidenceFileError) as caught:
        _samples(f"object,status\n{body}\n")
    assert str(MAX_SAMPLE_RECORDS) in str(caught.value)


def test_a_blank_object_is_refused_by_row() -> None:
    with pytest.raises(EvidenceFileError) as caught:
        _samples("object,status\n,Open\n")
    assert "row 2" in str(caught.value)
