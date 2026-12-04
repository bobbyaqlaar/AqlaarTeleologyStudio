"""Canonical Evidence v1 — the seam between adapters and validation.

An adapter knows one source and emits this. The validation layer reads this
and the engagement's artefacts, and never calls a source. Nothing downstream
of here knows whether a snapshot came from a file or a system API, which is
what makes PB-096 (evidence without a system API) possible at all.

Provenance travels in the document rather than beside it: a snapshot that
cannot say where it came from is not evidence. See
`.agent-rfc/designs/pb-083-evidence-architecture.md`.

Sections are additive and each defaults to empty, so a stored document means
what it meant when it was written: a `1.0` snapshot is an event log and no
other section, not a `1.1` snapshot with data missing. `contract_version` on
the document says which it is, which is the compatibility window an adapter
and a matcher that ship apart need.

- `1.0` — `events` (slice 1).
- `1.1` — adds `metrics`, `schema_fields` and `samples` (slice 2).
- `1.2` — adds `example_value` to a schema field (slice 3).
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

EVIDENCE_CONTRACT_VERSION = "1.2"

SourceKind = Literal["file", "api"]

#: What a snapshot's redaction claim rests on. There is no verified value:
#: nothing in this repository inspects a sample for identifiers, and a label
#: that implied otherwise would be false assurance.
Redaction = Literal["declared_by_uploader"]


class EvidenceEvent(BaseModel):
    """One row of an event log.

    `case_key` is opaque. An adapter projects the source's own case identifier
    to `case-N`, because conformance needs the grouping and the order within a
    case, not the identity, and a client's case id is usually an order, ticket
    or customer number.
    """

    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    case_key: str = Field(alias="caseKey")
    activity: str
    occurred_at: str = Field(alias="occurredAt")
    ordinal: int


class EvidenceMetric(BaseModel):
    """One measured number, over a period if the source gave one."""

    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    name: str
    value: float
    unit: str | None = None
    period_start: str | None = Field(default=None, alias="periodStart")
    period_end: str | None = Field(default=None, alias="periodEnd")


class EvidenceSchemaField(BaseModel):
    """One field of one object in the client's system.

    From a data-dictionary export, or from an adapter's schema discovery.
    `example_value` is an observation about this field, which is why it sits
    here rather than in `samples`: a sample is a record, and one value per
    field is not one.
    """

    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    object_name: str = Field(alias="objectName")
    field_name: str = Field(alias="fieldName")
    data_type: str | None = Field(default=None, alias="dataType")
    nullable: bool | None = None
    relates_to: str | None = Field(default=None, alias="relatesTo")
    #: None means no example was observed, which is not "the field is empty".
    example_value: str | None = Field(default=None, alias="exampleValue")


class EvidenceSample(BaseModel):
    """One sample record. Redacted by whoever uploaded it, not by this code."""

    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    object_name: str = Field(alias="objectName")
    ordinal: int
    values: dict[str, str] = Field(default_factory=dict)


class EvidenceDocument(BaseModel):
    """What an adapter hands over: where it came from, and what it saw."""

    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    contract_version: str = Field(
        default=EVIDENCE_CONTRACT_VERSION, alias="contractVersion"
    )
    source_kind: SourceKind = Field(alias="sourceKind")
    source_system: str = Field(alias="sourceSystem")
    source_name: str = Field(alias="sourceName")
    extract_id: str = Field(alias="extractId")
    extracted_at: str = Field(alias="extractedAt")
    extracted_by: str = Field(alias="extractedBy")
    #: Set only where a claim was made. `None` means none was made, which is
    #: not the same as "not redacted" and is not read as either.
    redaction: Redaction | None = None
    events: list[EvidenceEvent] = Field(default_factory=list)
    metrics: list[EvidenceMetric] = Field(default_factory=list)
    schema_fields: list[EvidenceSchemaField] = Field(
        default_factory=list, alias="schemaFields"
    )
    samples: list[EvidenceSample] = Field(default_factory=list)

    def activities(self) -> list[str]:
        """Distinct activity labels, in the order they were first seen."""
        seen: dict[str, None] = {}
        for event in self.events:
            seen.setdefault(event.activity, None)
        return list(seen)

    def summary(self) -> dict[str, int]:
        """Counts, for the snapshot row and the list endpoint.

        Only the sections this document actually carries appear, so a reader
        cannot mistake an absent section for a measured zero.
        """
        counts: dict[str, int] = {}
        if self.events:
            counts["cases"] = len({event.case_key for event in self.events})
            counts["events"] = len(self.events)
            counts["activities"] = len(self.activities())
        if self.metrics:
            counts["metrics"] = len(self.metrics)
        if self.schema_fields:
            counts["objects"] = len({f.object_name for f in self.schema_fields})
            counts["fields"] = len(self.schema_fields)
        if self.samples:
            counts["samples"] = len(self.samples)
        return counts
