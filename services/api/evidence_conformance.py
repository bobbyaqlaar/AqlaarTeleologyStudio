"""Deterministic conformance: evidence against the stored process.

Reads evidence and artefacts, and calls no source. Rules only in this slice —
exact step id, or label equality after lowercasing and collapsing whitespace.
Synonyms, a SKOS thesaurus, embeddings and an LLM judge are a later slice, so
every finding records the matcher that produced it and a confidence of 1.0,
and a rule can never be mistaken for a semantic candidate.
"""

from __future__ import annotations

from typing import Iterable, Literal

from pydantic import BaseModel, ConfigDict, Field

FindingType = Literal["confirms", "missing_in_template", "missing_in_system"]

#: The only matcher this slice has. A later one names itself differently.
EXACT = "exact"


class ConformanceFinding(BaseModel):
    """One claim about one activity or one step, with why it was made."""

    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    finding_type: FindingType = Field(alias="findingType")
    subject: str
    step_id: str | None = Field(default=None, alias="stepId")
    matcher: str = EXACT
    confidence: float = 1.0
    explanation: str


def normalise_label(label: str) -> str:
    """Lowercase and collapse whitespace. Nothing else — no stemming."""
    return " ".join(label.split()).lower()


def conformance_findings(
    activities: Iterable[str], steps: list[dict]
) -> list[ConformanceFinding]:
    """Compare a log's distinct activities with a stream's process steps.

    An activity matches a step by exact id or by normalised label. Returns one
    finding per distinct activity and one per unmatched step.
    """
    by_id: dict[str, dict] = {}
    by_label: dict[str, dict] = {}
    for step in steps:
        step_id = str(step.get("id") or "")
        if step_id:
            by_id[step_id] = step
        label = normalise_label(str(step.get("name") or ""))
        if label:
            by_label.setdefault(label, step)

    findings: list[ConformanceFinding] = []
    matched_step_ids: set[str] = set()
    seen: set[str] = set()

    for activity in activities:
        key = normalise_label(activity)
        if not key or key in seen:
            continue
        seen.add(key)

        step = by_id.get(activity.strip()) or by_label.get(key)
        if step is None:
            findings.append(
                ConformanceFinding(
                    finding_type="missing_in_template",
                    subject=activity.strip(),
                    explanation=(
                        "The event log records this activity and no process step "
                        "matches its id or label."
                    ),
                )
            )
            continue

        step_id = str(step.get("id") or "")
        matched_step_ids.add(step_id)
        findings.append(
            ConformanceFinding(
                finding_type="confirms",
                subject=activity.strip(),
                step_id=step_id,
                explanation=(
                    "The event log records this activity and the process has a "
                    "step with the same id or label."
                ),
            )
        )

    for step in steps:
        step_id = str(step.get("id") or "")
        if step_id in matched_step_ids:
            continue
        findings.append(
            ConformanceFinding(
                finding_type="missing_in_system",
                subject=str(step.get("name") or step_id),
                step_id=step_id or None,
                explanation=(
                    "The process has this step and no activity in the event log "
                    "matches its id or label."
                ),
            )
        )

    return findings
