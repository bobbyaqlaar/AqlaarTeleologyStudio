"""XES fills the same section as the CSV event log, and refuses the same way.

PB-096 slice 2. Untrusted XML, so a DOCTYPE is refused before parsing and
nothing is dropped: a trace or event that cannot be read refuses the upload.
"""

from __future__ import annotations

import pytest

from evidence_tabular import EvidenceFileError
from evidence_xes import parse_xes

GOOD = """<?xml version="1.0" encoding="UTF-8"?>
<log xes.version="1.0">
  <trace>
    <string key="concept:name" value="ORD-1001"/>
    <event>
      <string key="concept:name" value="Receive order"/>
      <date key="time:timestamp" value="2026-11-01T09:00:00Z"/>
    </event>
    <event>
      <string key="concept:name" value="Check credit"/>
      <date key="time:timestamp" value="2026-11-01T09:30:00Z"/>
    </event>
  </trace>
  <trace>
    <string key="concept:name" value="ORD-1002"/>
    <event>
      <string key="concept:name" value="Receive order"/>
      <date key="time:timestamp" value="2026-11-02T08:00:00Z"/>
    </event>
  </trace>
</log>
"""

NAMESPACED = """<?xml version="1.0" encoding="UTF-8"?>
<log xmlns="http://www.xes-standard.org/" xes.version="2.0">
  <trace>
    <string key="concept:name" value="CASE-1"/>
    <event>
      <string key="concept:name" value="Receive order"/>
      <date key="time:timestamp" value="2026-11-01T09:00:00Z"/>
    </event>
  </trace>
</log>
"""


def _parse(xes_text: str):
    return parse_xes(xes_text, source_name="acme.xes", extracted_by="user-consultant")


def test_a_good_log_becomes_a_document_with_provenance() -> None:
    doc = _parse(GOOD)

    assert doc.contract_version == "1.2"
    assert doc.source_kind == "file"
    assert doc.source_system == "event_log_xes"
    assert doc.source_name == "acme.xes"
    assert doc.extracted_by == "user-consultant"
    assert len(doc.events) == 3
    assert doc.summary() == {"cases": 2, "events": 3, "activities": 2}


def test_a_namespaced_log_is_read() -> None:
    doc = _parse(NAMESPACED)
    assert [event.activity for event in doc.events] == ["Receive order"]


def test_a_real_case_id_is_not_stored() -> None:
    doc = _parse(GOOD)
    assert [event.case_key for event in doc.events] == ["case-1", "case-1", "case-2"]
    for event in doc.events:
        assert "ORD-" not in event.case_key


def test_events_are_ordered_within_the_case() -> None:
    doc = _parse(GOOD)
    first_case = [e for e in doc.events if e.case_key == "case-1"]
    assert [e.activity for e in first_case] == ["Receive order", "Check credit"]
    assert [e.ordinal for e in first_case] == [0, 1]


def test_a_doctype_is_refused_before_parsing() -> None:
    with pytest.raises(EvidenceFileError) as caught:
        _parse(
            '<?xml version="1.0"?>\n'
            '<!DOCTYPE log [<!ENTITY a "aaaaaaaaaa">]>\n'
            "<log><trace>"
            '<string key="concept:name" value="A"/>'
            "<event>"
            '<string key="concept:name" value="&a;"/>'
            '<date key="time:timestamp" value="2026-11-01T09:00:00Z"/>'
            "</event></trace></log>"
        )
    assert "DOCTYPE" in str(caught.value)


def test_malformed_xml_is_refused() -> None:
    with pytest.raises(EvidenceFileError) as caught:
        _parse("<log><trace>")
    assert "well-formed" in str(caught.value)


def test_a_wrong_root_element_is_refused() -> None:
    with pytest.raises(EvidenceFileError) as caught:
        _parse("<traces></traces>")
    assert "expected <log>" in str(caught.value)


def test_a_log_with_no_traces_is_refused() -> None:
    with pytest.raises(EvidenceFileError) as caught:
        _parse("<log></log>")
    assert "no <trace>" in str(caught.value)


def test_a_trace_with_no_case_name_is_refused_by_position() -> None:
    with pytest.raises(EvidenceFileError) as caught:
        _parse(
            "<log><trace>"
            "<event>"
            '<string key="concept:name" value="Receive order"/>'
            '<date key="time:timestamp" value="2026-11-01T09:00:00Z"/>'
            "</event></trace></log>"
        )
    message = str(caught.value)
    assert "trace 1" in message
    assert "concept:name" in message


def test_a_trace_with_no_events_is_refused() -> None:
    with pytest.raises(EvidenceFileError) as caught:
        _parse('<log><trace><string key="concept:name" value="A"/></trace></log>')
    assert "no events" in str(caught.value)


def test_an_event_with_no_activity_is_refused_by_position() -> None:
    with pytest.raises(EvidenceFileError) as caught:
        _parse(
            "<log><trace>"
            '<string key="concept:name" value="A"/>'
            "<event>"
            '<date key="time:timestamp" value="2026-11-01T09:00:00Z"/>'
            "</event></trace></log>"
        )
    message = str(caught.value)
    assert "trace 1 event 1" in message


def test_an_event_with_a_bad_timestamp_is_refused_by_position() -> None:
    with pytest.raises(EvidenceFileError) as caught:
        _parse(
            "<log><trace>"
            '<string key="concept:name" value="A"/>'
            "<event>"
            '<string key="concept:name" value="Receive order"/>'
            '<date key="time:timestamp" value="last Tuesday"/>'
            "</event></trace></log>"
        )
    message = str(caught.value)
    assert "trace 1 event 1" in message
    assert "time:timestamp" in message


def test_an_empty_file_is_refused() -> None:
    with pytest.raises(EvidenceFileError):
        _parse("")


def test_a_refusal_carries_no_file_content() -> None:
    with pytest.raises(EvidenceFileError) as caught:
        _parse(
            "<log><trace>"
            '<string key="concept:name" value="ORD-SECRET-9"/>'
            "<event>"
            '<date key="time:timestamp" value="2026-11-01T09:00:00Z"/>'
            "</event></trace></log>"
        )
    assert "ORD-SECRET-9" not in str(caught.value)
