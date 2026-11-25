"""Canonical Evidence v1 — the seam between adapters and validation.

An adapter knows one source and emits this. The validation layer reads this
and the engagement's artefacts, and never calls a source. Nothing downstream
of here knows whether a snapshot came from a file or a system API, which is
what makes PB-096 (evidence without a system API) possible at all.

Provenance travels in the document rather than beside it: a snapshot that
cannot say where it came from is not evidence. See
`.agent-rfc/designs/pb-083-evidence-architecture.md`.

v1.0 carries the event-log section only. Schema, status values, metrics and
redacted samples are additive sections in later slices, with a version bump.
A section that is always empty would tell a reader nothing, so it is not
declared before something fills it.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

EVIDENCE_CONTRACT_VERSION = "1.0"

SourceKind = Literal["file", "api"]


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
    events: list[EvidenceEvent] = Field(default_factory=list)

    def activities(self) -> list[str]:
        """Distinct activity labels, in the order they were first seen."""
        seen: dict[str, None] = {}
        for event in self.events:
            seen.setdefault(event.activity, None)
        return list(seen)

    def summary(self) -> dict[str, int]:
        """Counts, for the snapshot row and the list endpoint."""
        return {
            "cases": len({event.case_key for event in self.events}),
            "events": len(self.events),
            "activities": len(self.activities()),
        }
