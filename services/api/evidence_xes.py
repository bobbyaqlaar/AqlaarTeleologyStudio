"""XES to Evidence v1 — the format a client's mining tool exports.

XES is an event log, so it fills the same section as the CSV adapter and
reuses its storage and its conformance matcher. Only the syntax is new.

The file is untrusted XML, which is a wider attack surface than CSV:

- A `DOCTYPE` is refused before parsing, so no DTD is processed and no entity
  is expanded. That is the billion-laughs class of attack, and refusing the
  declaration outright is stronger than relying on a parser's defaults.
- `xml.etree.ElementTree` resolves no external entities, so there is no XXE
  path even if a declaration slipped through.
- Bytes are capped before parsing, and events are capped while reading.

`defusedxml` would be the belt to this braces, but it is not a dependency and
this slice adds none; what is here does not depend on it.
"""

from __future__ import annotations

from xml.etree import ElementTree

from evidence_contract import EvidenceDocument
from evidence_event_shared import build_event_document, parse_timestamp
from evidence_tabular import MAX_CSV_ROWS, EvidenceFileError, check_size

SOURCE_SYSTEM = "event_log_xes"

KIND = "XES log"

CONCEPT_NAME = "concept:name"
TIME_TIMESTAMP = "time:timestamp"


def _local_name(tag: str) -> str:
    """`{http://www.xes-standard.org/}trace` -> `trace`."""
    return tag.rsplit("}", 1)[-1]


def _attribute(element: ElementTree.Element, key: str) -> str | None:
    """The XES attribute with this key, from a direct child of `element`.

    XES carries values as typed children (`<string key=… value=…/>`), not as
    XML attributes of the trace or event itself.
    """
    for child in element:
        if child.get("key") == key:
            value = child.get("value")
            return value if value is not None else None
    return None


def parse_xes(
    xes_text: str, *, source_name: str, extracted_by: str
) -> EvidenceDocument:
    """Parse XES into an Evidence v1 document.

    A trace with no `concept:name`, an event with no `concept:name`, or an
    event whose `time:timestamp` is not ISO 8601 refuses the whole upload and
    names the trace and event position. Nothing is dropped and nothing is
    invented; a missing event would make a conformance finding wrong.
    """
    check_size(xes_text, kind=KIND)

    if "<!DOCTYPE" in xes_text.upper():
        raise EvidenceFileError(
            f"{KIND} declares a DOCTYPE, which is not read. "
            "Export the log without a document type declaration."
        )

    try:
        root = ElementTree.fromstring(xes_text)
    except ElementTree.ParseError as exc:
        raise EvidenceFileError(f"{KIND} is not well-formed XML: {exc.msg}.") from exc

    if _local_name(root.tag) != "log":
        raise EvidenceFileError(
            f"{KIND} root element is <{_local_name(root.tag)}>, expected <log>."
        )

    traces = [child for child in root.iter() if _local_name(child.tag) == "trace"]
    if not traces:
        raise EvidenceFileError(f"{KIND} has no <trace> elements.")

    observations: list[tuple[str, object, int, str]] = []
    position = 0
    for trace_index, trace in enumerate(traces, start=1):
        case_id = (_attribute(trace, CONCEPT_NAME) or "").strip()
        if not case_id:
            raise EvidenceFileError(
                f"{KIND} trace {trace_index} has no {CONCEPT_NAME}."
            )

        events = [child for child in trace if _local_name(child.tag) == "event"]
        if not events:
            raise EvidenceFileError(f"{KIND} trace {trace_index} has no events.")

        for event_index, event in enumerate(events, start=1):
            if len(observations) >= MAX_CSV_ROWS:
                raise EvidenceFileError(
                    f"{KIND} has more than {MAX_CSV_ROWS} events, which is the limit."
                )
            activity = (_attribute(event, CONCEPT_NAME) or "").strip()
            if not activity:
                raise EvidenceFileError(
                    f"{KIND} trace {trace_index} event {event_index} "
                    f"has no {CONCEPT_NAME}."
                )
            occurred_at = parse_timestamp(_attribute(event, TIME_TIMESTAMP) or "")
            if occurred_at is None:
                raise EvidenceFileError(
                    f"{KIND} trace {trace_index} event {event_index} "
                    f"has a {TIME_TIMESTAMP} that is not ISO 8601."
                )
            observations.append((case_id, occurred_at, position, activity))
            position += 1

    return build_event_document(
        observations,
        source_system=SOURCE_SYSTEM,
        source_name=source_name,
        extracted_by=extracted_by,
    )
