"""Deterministic initiative candidates from an alignment report.

Rules run before the LLM. A candidate exists only when the same function
unit (or the stream-wide unit) scores below the gap threshold on at least
two loaded streams. Custom process ids are kept when they pass
validate_stream_or_custom.
"""

from __future__ import annotations

from alignment_router import AlignmentReportModel, AlignmentUnitModel
from engagements_router import FUNCTION_UNIT_DEFAULTS
from fastapi import HTTPException
from org_themes import ORG_THEMES
from stream_ids import STREAM_LABELS, validate_stream_or_custom

# Same band as the web score tone: below 70 is warning/error, not success.
GAP_SCORE = 70
MAX_INITIATIVES = 5


def _unit_label(function_unit: str | None) -> str:
    if not function_unit:
        return "Stream-wide work"
    defaults = FUNCTION_UNIT_DEFAULTS.get(function_unit)
    if defaults:
        return defaults["label"]
    return function_unit.replace("_", " ").replace("-", " ")


def _stream_label(stream_type: str, labels: dict[str, str] | None = None) -> str:
    """Client label, then the catalog name. The raw id is the last resort."""
    client = str((labels or {}).get(stream_type) or "").strip()
    if client:
        return client
    return STREAM_LABELS.get(stream_type, stream_type)


def normalize_initiative_item(
    item: dict, allowed: set[str], min_streams: int = 2
) -> dict | None:
    """Drop unknown or unloaded streams. None when fewer than `min_streams` remain.

    A draft spans two processes; one is enough for a person (PB-110)."""
    streams: list[str] = []
    for raw in item.get("streams") or []:
        norm = str(raw).strip().lower()
        try:
            validate_stream_or_custom(norm)
        except HTTPException:
            continue
        if norm in allowed and norm not in streams:
            streams.append(norm)
    if len(streams) < min_streams:
        return None

    links: list[dict] = []
    seen_links: set[str] = set()
    for link in item.get("streamLinks") or []:
        if not isinstance(link, dict):
            continue
        stream_type = str(link.get("streamType", "")).strip().lower()
        if stream_type not in streams or stream_type in seen_links:
            continue
        seen_links.add(stream_type)
        links.append(
            {
                "streamType": stream_type,
                "role": str(link.get("role") or "").strip() or "Included",
                "stepNames": [
                    str(name)
                    for name in (link.get("stepNames") or [])
                    if str(name).strip()
                ],
                "classLabels": [
                    str(label)
                    for label in (link.get("classLabels") or [])
                    if str(label).strip()
                ],
            }
        )
    for stream_type in streams:
        if stream_type not in seen_links:
            links.append(
                {
                    "streamType": stream_type,
                    "role": "Included",
                    "stepNames": [],
                    "classLabels": [],
                }
            )

    function_units: list[str] = []
    for raw in item.get("functionUnits") or []:
        unit = str(raw).strip()
        if unit and unit not in function_units:
            function_units.append(unit)

    horizon = str(item.get("horizon") or "next")
    if horizon not in ("now", "next", "later"):
        horizon = "next"

    impact = item.get("orgImpact") or {}
    org_impact = {
        theme: text
        for theme in ORG_THEMES
        if (text := str(impact.get(theme) or "").strip())
    }
    name = str(item.get("name") or "").strip() or "Untitled initiative"
    return {
        "name": name,
        "narrative": str(item.get("narrative") or "").strip(),
        "streams": streams,
        "functionUnits": function_units,
        "streamLinks": links,
        "consolidates": [
            str(gap).strip()
            for gap in (item.get("consolidates") or [])
            if str(gap).strip()
        ],
        "orgImpact": org_impact,
        "horizon": horizon,
    }


def _draft_from_bucket(
    function_unit: str | None,
    by_stream: dict[str, AlignmentUnitModel],
    stream_order: list[str],
    stream_labels: dict[str, str] | None = None,
) -> dict:
    streams = sorted(
        by_stream,
        key=lambda stream_type: (
            stream_order.index(stream_type)
            if stream_type in stream_order
            else len(stream_order)
        ),
    )
    worst = min(unit.score for unit in by_stream.values())
    label = _unit_label(function_unit)
    score_bits = [
        f"{_stream_label(stream_type, stream_labels)} {by_stream[stream_type].score}/100"
        for stream_type in streams
    ]
    gaps: list[str] = []
    for stream_type in streams:
        for gap in by_stream[stream_type].gaps:
            text = str(gap).strip()
            if text and text not in gaps:
                gaps.append(text)

    narrative = (
        f"{label} scores below target on {len(streams)} processes "
        f"(worst {worst}/100 — {'; '.join(score_bits)}). "
        "Built from alignment scores before any AI draft."
    )
    if gaps:
        narrative += " Stated gaps: " + "; ".join(gaps[:3]) + "."

    org_impact: dict[str, str] = {}
    for theme in ORG_THEMES:
        bits: list[str] = []
        for unit in by_stream.values():
            for value in (unit.org_ambitions or {}).get(theme) or []:
                text = str(value).strip()
                if text and text not in bits:
                    bits.append(text)
        if bits:
            org_impact[theme] = "; ".join(bits)

    if function_unit:
        name = f"Close {label} gaps across {len(streams)} processes"
    else:
        name = f"Raise alignment across {len(streams)} processes"

    horizon = "now" if worst < 40 else "next"
    return {
        "name": name,
        "narrative": narrative,
        "streams": streams,
        "functionUnits": [function_unit] if function_unit else [],
        "streamLinks": [
            {
                "streamType": stream_type,
                "role": f"Alignment {by_stream[stream_type].score}/100",
                "stepNames": list(by_stream[stream_type].evidence.step_names),
                "classLabels": [],
            }
            for stream_type in streams
        ],
        "consolidates": gaps[:8],
        "orgImpact": org_impact,
        "horizon": horizon,
        "_minScore": worst,
    }


def deterministic_initiatives(
    report: AlignmentReportModel,
    stream_labels: dict[str, str] | None = None,
) -> list[dict]:
    """Cross-stream candidates. Empty when no unit is weak on two streams.

    `stream_labels` is the engagement's client names (`value_streams_config`
    label by type). The sentence uses those names. Stream ids stay on `streams`.
    """
    allowed = {stream.stream_type for stream in report.streams}
    stream_order = [stream.stream_type for stream in report.streams]
    buckets: dict[str, list[tuple[str, AlignmentUnitModel]]] = {}

    for stream in report.streams:
        try:
            validate_stream_or_custom(stream.stream_type)
        except HTTPException:
            continue
        for unit in stream.units:
            if unit.score >= GAP_SCORE:
                continue
            key = unit.function_unit or ""
            buckets.setdefault(key, []).append((stream.stream_type, unit))

    drafts: list[dict] = []
    for key, pairs in buckets.items():
        by_stream: dict[str, AlignmentUnitModel] = {}
        for stream_type, unit in pairs:
            if stream_type not in allowed:
                continue
            current = by_stream.get(stream_type)
            if current is None or unit.score < current.score:
                by_stream[stream_type] = unit
        if len(by_stream) < 2:
            continue
        drafts.append(
            _draft_from_bucket(key or None, by_stream, stream_order, stream_labels)
        )

    drafts.sort(key=lambda item: (item["_minScore"], item["name"]))
    cleaned: list[dict] = []
    for item in drafts[:MAX_INITIATIVES]:
        item.pop("_minScore", None)
        normalized = normalize_initiative_item(item, allowed)
        if normalized is not None:
            cleaned.append(normalized)
    return cleaned
