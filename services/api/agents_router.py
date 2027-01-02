"""Phase 2 — autonomous drafting agents (spec §16).

The first agent drafts the teleology matrix for a stream from everything
the platform already knows: the customized BPMN map (function/system tags,
connector-imported values), open stakeholder comments, and the engagement's
ontology classes. Drafts land as normal *draft* rows for the consultant to
verify and edit — workshops shift toward verification, never auto-approval.

Rows that are already in_review/approved are never touched. On a draft row the
draft is added beside what is there; nothing is removed (PB-143, PB-146). Every
run is audit-logged with the LLM source.
"""

from __future__ import annotations

import asyncio
import logging
import uuid
from datetime import UTC, datetime
from typing import Literal

from agent_schedule import (
    JOB_TYPES,
    is_within_floor,
    mark_run_failure,
    mark_run_success,
    require_cron_secret,
    select_due_schedules,
)
from alignment_router import (
    AlignmentStreamModel,
    build_alignment_report,
    stream_has_goals,
)
from audit import Actor, record_audit
from bpmn_edit import apply_bpmn_op, is_linear_process
from bpmn_utils import extract_tasks
from db import get_session, now_iso
from db_models import (
    AgentScheduleRow,
    ApplicationRow,
    CommentRow,
    EngagementRow,
    InitiativeRow,
    ProcessStateRow,
    SolutionOptionRow,
    TeleologyRowDB,
)
from fastapi import APIRouter, Depends, Header, HTTPException

from membership import gate_engagement_access
from fuseki_client import FusekiClient
from fuseki_safe import fetch_graph_or_empty
from inventory_store import entries, suggestions, with_names
from initiative_draft import deterministic_initiatives, normalize_initiative_item
from llm import LlmUnavailable, generate_json
from models import RunDueResponseModel, RunDueResultModel
from process_router import ProcessStateModel, locked_state
from pydantic import BaseModel, ConfigDict, Field
from scope import ConsultantDep
from solutions_router import (
    InitiativeModel,
    SolutionOptionModel,
    initiative_to_model,
    option_to_model,
)
from sqlmodel import select
from stream_ids import validate_stream_or_custom
from teleology_router import add_draft, blank_row, insert_missing

router = APIRouter(
    prefix="/api/v1/agents",
    tags=["agents"],
    dependencies=[Depends(gate_engagement_access)],
)
fuseki = FusekiClient()
logger = logging.getLogger(__name__)


def _model_unavailable(step: str, cause: LlmUnavailable) -> HTTPException:
    """No model answered. The cause can name our account, so only the log has it."""
    logger.warning("%s: no model answered: %s", step, cause)
    return HTTPException(
        status_code=502,
        detail="The AI model is unavailable, so nothing was drafted. "
        "Try again later, or carry on by hand.",
    )


STRING_LIST = {"type": "array", "items": {"type": "string"}}

DRAFT_SCHEMA = {
    "type": "object",
    "properties": {
        "rows": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "functionUnit": {"type": ["string", "null"]},
                    "goals": STRING_LIST,
                    "gaps": STRING_LIST,
                    "ambitions": STRING_LIST,
                    "orgAmbitions": {
                        "type": "object",
                        "properties": {
                            "revenue": STRING_LIST,
                            "cost": STRING_LIST,
                            "cx": STRING_LIST,
                            "ttm": STRING_LIST,
                        },
                        "required": ["revenue", "cost", "cx", "ttm"],
                        "additionalProperties": False,
                    },
                },
                "required": [
                    "functionUnit",
                    "goals",
                    "gaps",
                    "ambitions",
                    "orgAmbitions",
                ],
                "additionalProperties": False,
            },
        }
    },
    "required": ["rows"],
    "additionalProperties": False,
}

SYSTEM_PROMPT = """You are a transformation consultant's drafting agent. \
From the current state of a client's value-stream process map — steps, \
owning function units, enterprise systems, live values imported from those \
systems, and stakeholder workshop comments — draft the teleology matrix: \
what the client is trying to achieve (goals), what blocks them today \
(gaps), and what they should pursue (ambitions), plus organization-level \
ambitions across revenue / cost / customer experience (cx) / time-to-market \
(ttm) themes.

Rules:
- One row with functionUnit null (stream-wide), plus one row per function \
unit that appears in the process map (use the exact ids given).
- 2-4 items per list; each one concrete, workshop-ready, grounded in the \
provided evidence (name specific steps, systems, or comment themes — no \
generic filler).
- Gaps must reflect real signals: untagged steps, steps with no owning \
system, unresolved comments, conflicting imported values.
- These are DRAFTS for human verification, not final answers."""


class DraftedRowModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    id: str
    function_unit: str | None = Field(default=None, alias="functionUnit")
    action: str  # created | updated | skipped_not_draft


class DraftResultModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    engagement_id: str = Field(alias="engagementId")
    stream_type: str = Field(alias="streamType")
    rows: list[DraftedRowModel]
    source: str  # generate_json's provider: ollama | stub | openrouter | claude


def _build_context(
    industry: str,
    stream_type: str,
    tasks: list[dict],
    element_meta: dict,
    comments: list[CommentRow],
    ontology_labels: list[str],
) -> str:
    lines = [f"Industry: {industry} · Value stream: {stream_type.upper()}", ""]
    lines.append("Process steps (function unit · systems · imported values):")
    for task in tasks:
        meta = element_meta.get(task["id"], {})
        connector_data = meta.get("connectorData", {})
        imported = (
            "; ".join(f"{k}={v}" for k, v in connector_data.items())
            if connector_data
            else "none"
        )
        lines.append(
            f"- {task['name']} · function={meta.get('functionUnit', 'UNTAGGED')} · "
            f"systems={', '.join(meta.get('systems', [])) or 'NONE'} · imported: {imported}"
        )
    lines.append("")
    if comments:
        lines.append("Open stakeholder comments:")
        for comment in comments:
            lines.append(
                f'- [{comment.author_name}/{comment.role}] on "{comment.target_label}": {comment.body}'
            )
        lines.append("")
    if ontology_labels:
        lines.append("Ontology classes: " + ", ".join(ontology_labels[:40]))
    return "\n".join(lines)


def _draft_context_industry(engagement: EngagementRow, stream_type: str) -> str:
    """Copied streams use sourceIndustry; else engagement.industry."""
    cfg = next(
        (
            item
            for item in (engagement.value_streams_config or [])
            if isinstance(item, dict) and item.get("type") == stream_type
        ),
        None,
    )
    if cfg and cfg.get("origin") == "copied" and cfg.get("sourceIndustry"):
        return str(cfg["sourceIndustry"])
    return engagement.industry


@router.post(
    "/{engagement_id}/{stream_type}/draft-teleology",
    response_model=DraftResultModel,
)
async def draft_teleology(
    engagement_id: str, stream_type: str, actor: Actor = ConsultantDep
) -> DraftResultModel:
    validate_stream_or_custom(stream_type)

    def _load_context():
        # PB-132: in a thread, so a slow DB call cannot stop the whole API.
        with get_session() as session:
            engagement = session.get(EngagementRow, engagement_id)
            if not engagement:
                raise HTTPException(status_code=404, detail="Engagement not found")
            industry = _draft_context_industry(engagement, stream_type)
            state = session.get(ProcessStateRow, (engagement_id, stream_type))
            if not state:
                raise HTTPException(
                    status_code=409,
                    detail="Load the stream baseline and open the process map first.",
                )
            tasks = extract_tasks(state.bpmn_xml)
            element_meta = with_names(session, engagement_id, state.element_meta)
            comments = session.exec(
                select(CommentRow).where(
                    CommentRow.engagement_id == engagement_id,
                    CommentRow.stream_type == stream_type,
                    CommentRow.resolved.is_(False),
                )
            ).all()
            for comment in comments:
                session.expunge(comment)
            return industry, tasks, element_meta, comments

    industry, tasks, element_meta, comments = await asyncio.to_thread(_load_context)

    classes = await fetch_graph_or_empty(fuseki, engagement_id, stream_type)
    labels = [item["label"] for item in classes]

    function_units = sorted(
        {
            meta["functionUnit"]
            for meta in element_meta.values()
            if meta.get("functionUnit")
        }
    )
    user_prompt = _build_context(
        industry, stream_type, tasks, element_meta, comments, labels
    )
    if function_units:
        user_prompt += (
            "\n\nFunction units present (draft one drill-down row for each): "
            + ", ".join(function_units)
        )

    try:
        payload, source = await generate_json(
            SYSTEM_PROMPT, user_prompt, DRAFT_SCHEMA, max_tokens=8192
        )
    except LlmUnavailable as exc:
        raise _model_unavailable("Target-state draft", exc) from exc

    results: list[DraftedRowModel] = []

    def _persist_rows():
        # PB-132: in a thread, so a slow DB call cannot stop the whole API.
        with get_session() as session:
            drafts = [
                (drafted.get("functionUnit") or None, drafted)
                for drafted in payload.get("rows", [])
            ]
            in_process = (
                TeleologyRowDB.engagement_id == engagement_id,
                TeleologyRowDB.stream_type == stream_type,
            )
            stored = set(
                session.exec(select(TeleologyRowDB.function_unit).where(*in_process))
            )
            created = insert_missing(
                session,
                [
                    blank_row(engagement_id, stream_type, unit)
                    for unit in {unit for unit, _ in drafts} - stored
                ],
            )
            # PB-165. Read and locked only now: a row may have been written, or
            # submitted, since the model was asked.
            rows = {
                row.function_unit: row
                for row in session.exec(
                    select(TeleologyRowDB)
                    .where(*in_process)
                    .order_by(TeleologyRowDB.id)
                    .with_for_update()
                )
            }
            for function_unit, drafted in drafts:
                row = rows[function_unit]
                if row.approval_status != "draft":
                    action = "skipped_not_draft"
                else:
                    add_draft(row, drafted)
                    row.updated_at = now_iso()
                    session.add(row)
                    action = "created" if row.id in created else "updated"
                    created.discard(row.id)
                results.append(
                    DraftedRowModel(
                        id=row.id, function_unit=function_unit, action=action
                    )
                )

            record_audit(
                session,
                actor,
                action="agent.teleology_drafted",
                artefact_type="teleology_row",
                artefact_id=f"{engagement_id}/{stream_type}",
                engagement_id=engagement_id,
                detail={
                    "streamType": stream_type,
                    "source": source,
                    "rows": [r.action for r in results],
                },
            )
            session.commit()

    await asyncio.to_thread(_persist_rows)

    return DraftResultModel(
        engagement_id=engagement_id,
        stream_type=stream_type,
        rows=results,
        source=source,
    )


# --- Gap-bridge agent (stream-scoped solution options) ---------------------

LEVEL = {"type": "string", "enum": ["low", "medium", "high"]}

OPTIONS_SCHEMA = {
    "type": "object",
    "properties": {
        "options": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "functionUnit": {"type": ["string", "null"]},
                    "title": {"type": "string"},
                    "optionType": {
                        "type": "string",
                        "enum": ["quick_win", "strategic", "transformational"],
                    },
                    "rationale": {"type": "string"},
                    "proposedChanges": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "kind": {
                                    "type": "string",
                                    "enum": [
                                        "add_step",
                                        "modify_step",
                                        "tag_system",
                                        "add_class",
                                        "link_class_goal",
                                        "update_teleology",
                                        "other",
                                    ],
                                },
                                "description": {"type": "string"},
                                "targetId": {"type": ["string", "null"]},
                                "targetLabel": {"type": ["string", "null"]},
                            },
                            "required": [
                                "kind",
                                "description",
                                "targetId",
                                "targetLabel",
                            ],
                            "additionalProperties": False,
                        },
                    },
                    "impactedStepNames": {"type": "array", "items": {"type": "string"}},
                    "impactedClassLabels": {
                        "type": "array",
                        "items": {"type": "string"},
                    },
                    "effort": LEVEL,
                    "impact": LEVEL,
                },
                "required": [
                    "functionUnit",
                    "title",
                    "optionType",
                    "rationale",
                    "proposedChanges",
                    "impactedStepNames",
                    "impactedClassLabels",
                    "effort",
                    "impact",
                ],
                "additionalProperties": False,
            },
        }
    },
    "required": ["options"],
    "additionalProperties": False,
}

BRIDGE_SYSTEM_PROMPT = """You are a transformation consultant's gap-bridging \
agent. You are given the alignment picture for ONE value stream: the target \
teleology (goals, ambitions, org-theme ambitions per function unit), the \
client's stated gaps, and the current-state evidence (process steps with \
function/system tags, ontology classes and their links, unresolved \
stakeholder comments, and a computed alignment score with its breakdown).

Propose solution options that connect the current state to the teleology — \
concrete moves that close specific gaps.

Rules:
- 3-6 options, each addressing a specific gap or weak score component.
- Stay INSIDE this value stream: process steps, ontology classes, system \
tagging, teleology refinements. Cross-stream transformation ideas are out of \
scope here (a separate initiatives agent handles those).
- Each option: sharp title (<=10 words), optionType quick_win (days-weeks, \
low risk), strategic (a quarter), or transformational (structural change), \
a rationale naming the evidence it responds to, and 1-4 proposedChanges \
with concrete kinds. Use exact step names / class labels / function unit \
ids from the evidence.
- functionUnit: the unit the option mostly belongs to, or null if stream-wide.
- These are DRAFTS for the consultant to accept or dismiss, never \
auto-applied."""


class BridgeResultModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    engagement_id: str = Field(alias="engagementId")
    stream_type: str = Field(alias="streamType")
    options: list[SolutionOptionModel]
    source: str


def _serialize_stream_alignment(stream: AlignmentStreamModel) -> str:
    lines = [
        f"Value stream: {stream.stream_type.upper()} "
        f"(approval: {stream.approval_status})",
        "",
    ]
    for unit in stream.units:
        label = unit.function_unit or "STREAM-WIDE"
        ev = unit.evidence
        lines.append(
            f"[{label}] score {unit.score}/100 "
            f"(goals {unit.score_breakdown.goals_defined}/20, process "
            f"{unit.score_breakdown.process_evidence}/20, systems "
            f"{unit.score_breakdown.system_coverage}/20, ontology "
            f"{unit.score_breakdown.ontology_coverage}/20, goal-trace "
            f"{unit.score_breakdown.goal_traceability}/10, feedback "
            f"{unit.score_breakdown.feedback_clear}/10)"
        )
        if unit.goals:
            lines.append(f"  goals: {'; '.join(unit.goals)}")
        if unit.gaps:
            lines.append(f"  stated gaps: {'; '.join(unit.gaps)}")
        if unit.ambitions:
            lines.append(f"  ambitions: {'; '.join(unit.ambitions)}")
        themes = {
            theme: values
            for theme, values in (unit.org_ambitions or {}).items()
            if values
        }
        if themes:
            lines.append(
                "  org themes: "
                + " | ".join(f"{t}: {'; '.join(v)}" for t, v in themes.items())
            )
        lines.append(
            f"  evidence: {ev.step_count} steps ({ev.steps_with_systems} with "
            f"systems: {', '.join(ev.systems) or 'none'}), "
            f"{ev.ontology_classes} ontology classes "
            f"({ev.bpmn_linked_classes} BPMN-linked, {ev.goal_linked_classes} "
            f"goal-linked), "
            + (
                "no feedback filed"
                if ev.comment_count <= 0
                else f"{ev.open_comments} open of {ev.comment_count} comments"
            )
        )
        if ev.step_names:
            lines.append(f"  steps: {', '.join(ev.step_names)}")
        lines.append("")
    return "\n".join(lines)


@router.post(
    "/{engagement_id}/{stream_type}/bridge-gaps",
    response_model=BridgeResultModel,
)
async def bridge_gaps(
    engagement_id: str, stream_type: str, actor: Actor = ConsultantDep
) -> BridgeResultModel:
    validate_stream_or_custom(stream_type)

    report = await build_alignment_report(engagement_id)
    stream = next((s for s in report.streams if s.stream_type == stream_type), None)
    if stream is None:
        raise HTTPException(
            status_code=409,
            detail="Load the stream baseline before bridging gaps.",
        )
    if not stream_has_goals(stream):
        raise HTTPException(
            status_code=409,
            detail="Add a goal before bridging gaps.",
        )

    row_id_by_unit = {u.function_unit: u.teleology_row_id for u in stream.units}
    classes = await fetch_graph_or_empty(fuseki, engagement_id, stream_type)
    class_by_label = {c["label"]: c["uri"] for c in classes}

    try:
        payload, source = await generate_json(
            BRIDGE_SYSTEM_PROMPT,
            _serialize_stream_alignment(stream),
            OPTIONS_SCHEMA,
            max_tokens=8192,
        )
    except LlmUnavailable as exc:
        raise _model_unavailable("Gap options", exc) from exc

    models: list[SolutionOptionModel] = []

    def _persist_options():
        # PB-132: in a thread, so a slow DB call cannot stop the whole API.
        with get_session() as session:
            # Refresh drafts; accepted/dismissed options are history and stay.
            stale = session.exec(
                select(SolutionOptionRow).where(
                    SolutionOptionRow.engagement_id == engagement_id,
                    SolutionOptionRow.stream_type == stream_type,
                    SolutionOptionRow.status == "draft",
                )
            ).all()
            for row in stale:
                session.delete(row)

            for item in payload.get("options", []):
                unit = item.get("functionUnit") or None
                row = SolutionOptionRow(
                    id=f"opt-{uuid.uuid4().hex[:12]}",
                    engagement_id=engagement_id,
                    stream_type=stream_type,
                    function_unit=unit,
                    teleology_row_id=row_id_by_unit.get(unit),
                    title=item.get("title", "Untitled option"),
                    option_type=item.get("optionType", "strategic"),
                    rationale=item.get("rationale", ""),
                    proposed_changes=item.get("proposedChanges", []),
                    impacted_steps=[
                        {"name": name} for name in item.get("impactedStepNames", [])
                    ],
                    impacted_classes=[
                        {"label": label, "uri": class_by_label.get(label)}
                        for label in item.get("impactedClassLabels", [])
                    ],
                    effort=item.get("effort", "medium"),
                    impact=item.get("impact", "medium"),
                    status="draft",
                    source=source,
                    created_at=now_iso(),
                    updated_at=now_iso(),
                )
                session.add(row)
                models.append(option_to_model(row))

            record_audit(
                session,
                actor,
                action="agent.gaps_bridged",
                artefact_type="solution_option",
                artefact_id=f"{engagement_id}/{stream_type}",
                engagement_id=engagement_id,
                detail={
                    "streamType": stream_type,
                    "source": source,
                    "drafted": len(models),
                    "replacedDrafts": len(stale),
                },
            )
            session.commit()

    await asyncio.to_thread(_persist_options)

    return BridgeResultModel(
        engagement_id=engagement_id,
        stream_type=stream_type,
        options=models,
        source=source,
    )


# --- Initiative candidates agent (cross-stream) -----------------------------

# PB-131: the prompt's upper bound, read by the prompt, the schema and the
# route. Without maxItems, constrained decoding lets a model write to the token
# cap (measured on gap analysis: 2048 tokens, truncated, discarded). No
# minItems: a floor would make the model invent initiatives to fill it.
MAX_INITIATIVES = 5

INITIATIVES_SCHEMA = {
    "type": "object",
    "properties": {
        "initiatives": {
            "type": "array",
            "maxItems": MAX_INITIATIVES,
            "items": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "narrative": {"type": "string"},
                    "streams": {"type": "array", "items": {"type": "string"}},
                    "functionUnits": {"type": "array", "items": {"type": "string"}},
                    "streamLinks": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "streamType": {"type": "string"},
                                "role": {"type": "string"},
                                "stepNames": {
                                    "type": "array",
                                    "items": {"type": "string"},
                                },
                                "classLabels": {
                                    "type": "array",
                                    "items": {"type": "string"},
                                },
                            },
                            "required": [
                                "streamType",
                                "role",
                                "stepNames",
                                "classLabels",
                            ],
                            "additionalProperties": False,
                        },
                    },
                    "consolidates": {"type": "array", "items": {"type": "string"}},
                    "orgImpact": {
                        "type": "object",
                        "properties": {
                            "revenue": {"type": "string"},
                            "cost": {"type": "string"},
                            "cx": {"type": "string"},
                            "ttm": {"type": "string"},
                        },
                        "required": ["revenue", "cost", "cx", "ttm"],
                        "additionalProperties": False,
                    },
                    "horizon": {"type": "string", "enum": ["now", "next", "later"]},
                },
                "required": [
                    "name",
                    "narrative",
                    "streams",
                    "functionUnits",
                    "streamLinks",
                    "consolidates",
                    "orgImpact",
                    "horizon",
                ],
                "additionalProperties": False,
            },
        }
    },
    "required": ["initiatives"],
    "additionalProperties": False,
}

INITIATIVES_SYSTEM_PROMPT = f"""You are a transformation consultant's \
initiative-drafting agent. You see the WHOLE engagement: every value \
stream's alignment picture (teleology targets, stated gaps, current-state \
evidence, scores) plus the stream-scoped solution options already drafted \
or accepted.

Draft transformation initiative candidates — the bigger-picture moves that \
individual streams cannot see. An initiative earns its place by SPANNING \
streams: e.g. a master-data backbone that O2C, P2P and C2M all depend on, \
or an automation platform reused across function units.

Rules:
- 2-{MAX_INITIATIVES} initiatives, each spanning AT LEAST TWO streams. Single-stream ideas \
belong to solution options, not here.
- streamLinks: for each touched stream, its role in the initiative (one \
short phrase) and the exact step names / ontology class labels it connects. \
This is how the initiative "links the streams together" — be specific.
- consolidates: which stated gaps or existing option titles (verbatim \
strings from the input) this initiative absorbs or supersedes.
- orgImpact: one sentence per theme (revenue / cost / cx / ttm); empty \
string when no meaningful impact.
- horizon: now (start immediately), next (this year), later (foundational, \
sequence after prerequisites).
- narrative: 2-4 sentences a stakeholder executive would understand.
- These are DRAFTS for the consultant to accept or dismiss."""


class InitiativesResultModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    engagement_id: str = Field(alias="engagementId")
    initiatives: list[InitiativeModel]
    source: str
    # Candidates not stored because a person's draft has that name (PB-110).
    left_out: int = Field(alias="leftOut")


@router.post(
    "/{engagement_id}/draft-initiatives",
    response_model=InitiativesResultModel,
)
async def draft_initiatives(
    engagement_id: str, actor: Actor = ConsultantDep
) -> InitiativesResultModel:
    report = await build_alignment_report(engagement_id)
    if len(report.streams) < 2:
        raise HTTPException(
            status_code=409,
            detail="Initiative candidates need at least two loaded streams.",
        )

    allowed = {stream.stream_type for stream in report.streams}
    stream_labels: dict[str, str] = {}

    def _load_stream_labels():
        # PB-132: in a thread, so a slow DB call cannot stop the whole API.
        with get_session() as session:
            engagement = session.get(EngagementRow, engagement_id)
            if engagement is not None:
                for item in engagement.value_streams_config or []:
                    if not isinstance(item, dict):
                        continue
                    stream_type = str(item.get("type") or "").strip()
                    label = str(item.get("label") or "").strip()
                    if stream_type and label:
                        stream_labels[stream_type] = label

    await asyncio.to_thread(_load_stream_labels)
    heuristic_items = deterministic_initiatives(report, stream_labels)
    llm_items: list[dict] = []
    llm_source: str | None = None

    sections = [_serialize_stream_alignment(s) for s in report.streams]

    def _load_option_lines() -> list[str]:
        # PB-132: in a thread, so a slow DB call cannot stop the whole API.
        with get_session() as session:
            options = session.exec(
                select(SolutionOptionRow).where(
                    SolutionOptionRow.engagement_id == engagement_id,
                    SolutionOptionRow.status != "dismissed",
                )
            ).all()
            option_lines = [
                f"- [{o.stream_type.upper()}/{o.status}] {o.title} ({o.option_type}): {o.rationale}"
                for o in options
            ]
            return option_lines

    option_lines = await asyncio.to_thread(_load_option_lines)

    user_prompt = "\n".join(sections)
    if option_lines:
        user_prompt += "\n\nExisting stream-scoped solution options:\n" + "\n".join(
            option_lines
        )
    if heuristic_items:
        user_prompt += (
            "\n\nDeterministic candidates already drafted from alignment scores "
            "(do not repeat these names):\n"
            + "\n".join(f"- {item['name']}" for item in heuristic_items)
        )

    try:
        payload, llm_source = await generate_json(
            INITIATIVES_SYSTEM_PROMPT,
            user_prompt,
            INITIATIVES_SCHEMA,
            max_tokens=8192,
        )
    except LlmUnavailable as exc:
        # Fall back to the deterministic candidates, but not silently (PB-131).
        logger.warning(
            "initiative drafting for %s fell back to heuristics: %s",
            engagement_id,
            exc,
        )
        llm_source = None
    else:
        seen = {item["name"].casefold() for item in heuristic_items}
        for raw in payload.get("initiatives", []):
            # OpenRouter enforces no schema and Claude reads the bound only as a
            # description, so it is enforced here too.
            if len(llm_items) >= MAX_INITIATIVES:
                break
            normalized = normalize_initiative_item(raw, allowed)
            if normalized is None:
                continue
            if normalized["name"].casefold() in seen:
                continue
            seen.add(normalized["name"].casefold())
            llm_items.append(normalized)

    source = f"heuristic+{llm_source}" if llm_source else "heuristic"
    staged: list[tuple[dict, str]] = [
        (item, "heuristic") for item in heuristic_items
    ] + [(item, llm_source or "heuristic") for item in llm_items]

    models: list[InitiativeModel] = []

    def _persist_initiatives() -> int:
        # PB-132: in a thread, so a slow DB call cannot stop the whole API.
        replaced = 0
        with get_session() as session:
            # PB-110: what a person wrote or edited stays. The lock waits for an
            # edit in progress, so it is seen here and not deleted.
            drafts = session.exec(
                select(InitiativeRow)
                .where(
                    InitiativeRow.engagement_id == engagement_id,
                    InitiativeRow.status == "draft",
                )
                .with_for_update()
            ).all()
            kept_names = {row.name.casefold() for row in drafts if row.edited_by_person}
            fresh = [
                (item, row_source)
                for item, row_source in staged
                if item["name"].casefold() not in kept_names
            ]
            if fresh:
                stale = [row for row in drafts if not row.edited_by_person]
                replaced = len(stale)
                for row in stale:
                    session.delete(row)

                for item, row_source in fresh:
                    row = InitiativeRow(
                        id=f"init-{uuid.uuid4().hex[:12]}",
                        engagement_id=engagement_id,
                        name=item["name"],
                        narrative=item["narrative"],
                        streams=item["streams"],
                        function_units=item["functionUnits"],
                        stream_links=item["streamLinks"],
                        consolidates=item["consolidates"],
                        org_impact=item["orgImpact"],
                        horizon=item["horizon"],
                        status="draft",
                        source=row_source,
                        created_at=now_iso(),
                        updated_at=now_iso(),
                    )
                    session.add(row)
                    # A draft names no application, so there is none to look up.
                    models.append(initiative_to_model(row, {}))

            record_audit(
                session,
                actor,
                action="agent.initiatives_drafted",
                artefact_type="initiative",
                artefact_id=engagement_id,
                engagement_id=engagement_id,
                detail={
                    "source": source,
                    "drafted": len(models),
                    "replacedDrafts": replaced,
                    "leftOut": len(staged) - len(fresh),
                    "heuristic": len(heuristic_items),
                    "llm": len(llm_items),
                },
            )
            session.commit()
            return len(staged) - len(fresh)

    left_out = await asyncio.to_thread(_persist_initiatives)

    return InitiativesResultModel(
        engagement_id=engagement_id,
        initiatives=models,
        source=source,
        left_out=left_out,
    )


# ---------------------------------------------------------------------------
# Agent: draft process tags (function unit + systems per untagged step)

FUNCTION_UNIT_IDS = [
    "sales",
    "marketing",
    "customer_care",
    "finance",
    "procurement_scm",
    "production",
    "operations",
    "hr",
    "products",
    "it",
    "networks",
]


def _tags_schema(application_ids: list[str]) -> dict:
    return {
        "type": "object",
        "properties": {
            "suggestions": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "taskId": {"type": "string"},
                        "functionUnit": {"type": "string", "enum": FUNCTION_UNIT_IDS},
                        "systems": {
                            "type": "array",
                            "items": {"type": "string", "enum": application_ids},
                        },
                        "rationale": {"type": "string"},
                    },
                    "required": ["taskId", "functionUnit", "systems", "rationale"],
                    "additionalProperties": False,
                },
            }
        },
        "required": ["suggestions"],
        "additionalProperties": False,
    }


TAGS_SYSTEM_PROMPT = """You are a transformation consultant's drafting agent. \
For each UNTAGGED step of a value-stream process map, propose which \
enterprise function unit owns it and which applications (0-2, from \
the given list) most likely run it today for this client.

Rules:
- Only propose for the task ids listed as untagged; use those ids verbatim.
- functionUnit must be one of the given ids; systems only ids from the list. \
Prefer the client's own applications, then industry-typical ones \
(e.g. amdocs/netcracker for telecom BSS/OSS; "spreadsheet" when a step is \
usually manual).
- rationale: one short sentence a consultant can verify in a workshop.
- These are DRAFTS for human verification — the consultant accepts or \
dismisses each one."""


class TagSuggestionModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    task_id: str = Field(alias="taskId")
    task_name: str = Field(alias="taskName")
    function_unit: str = Field(alias="functionUnit")
    systems: list[str]
    rationale: str


class TagsResultModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    engagement_id: str = Field(alias="engagementId")
    stream_type: str = Field(alias="streamType")
    suggestions: list[TagSuggestionModel]
    source: str


@router.post(
    "/{engagement_id}/{stream_type}/draft-process-tags",
    response_model=TagsResultModel,
)
async def draft_process_tags(
    engagement_id: str, stream_type: str, actor: Actor = ConsultantDep
) -> TagsResultModel:
    """Propose function/system tags for untagged steps. Proposals are stored
    as element_meta.aiSuggestion — the real tags are only written when the
    consultant accepts them in the process workspace."""
    return await _run_draft_process_tags(engagement_id, stream_type, actor)


def _application_lines(heading: str, names: dict[str, str]) -> str:
    if not names:
        return ""
    listed = "\n".join(f"- {app_id} · {name}" for app_id, name in names.items())
    return f"{heading} (id · name):\n{listed}\n\n"


async def _run_draft_process_tags(
    engagement_id: str, stream_type: str, actor: Actor
) -> TagsResultModel:
    validate_stream_or_custom(stream_type)

    def _load_tags_context():
        # PB-132: in a thread, so a slow DB call cannot stop the whole API.
        with get_session() as session:
            engagement = session.get(EngagementRow, engagement_id)
            if not engagement:
                raise HTTPException(status_code=404, detail="Engagement not found")
            industry = engagement.industry
            state = session.get(ProcessStateRow, (engagement_id, stream_type))
            if not state:
                raise HTTPException(
                    status_code=409,
                    detail="Load the stream baseline and open the process map first.",
                )
            tasks = extract_tasks(state.bpmn_xml)
            element_meta = dict(state.element_meta or {})
            owned = entries(session, ApplicationRow, engagement_id)
            # Ids and names only: an owner can be a person.
            own = {row.id: row.name for row in owned}
            suggested = {vendor.id: vendor.name for vendor in suggestions(owned)}
            return industry, tasks, element_meta, own, suggested

    industry, tasks, element_meta, own, suggested = await asyncio.to_thread(
        _load_tags_context
    )

    untagged = [
        t for t in tasks if not element_meta.get(t["id"], {}).get("functionUnit")
    ]
    if not untagged:
        return TagsResultModel(
            engagement_id=engagement_id,
            stream_type=stream_type,
            suggestions=[],
            source="none",
        )

    tagged_lines = [
        f"- {t['name']} → {element_meta[t['id']]['functionUnit']}"
        for t in tasks
        if element_meta.get(t["id"], {}).get("functionUnit")
    ]
    user_prompt = (
        f"Industry: {industry} · Value stream: {stream_type.upper()}\n\n"
        + _application_lines("The client's applications", own)
        + _application_lines("Other applications it may run", suggested)
        + "Untagged steps (propose for each):\n"
        + "\n".join(f"- id={t['id']} · {t['name']}" for t in untagged)
        + (
            "\n\nAlready-tagged steps (for consistency):\n" + "\n".join(tagged_lines)
            if tagged_lines
            else ""
        )
    )

    try:
        payload, source = await generate_json(
            TAGS_SYSTEM_PROMPT,
            user_prompt,
            _tags_schema([*own, *suggested]),
            max_tokens=8192,
        )
    except LlmUnavailable as exc:
        raise _model_unavailable("Process tags", exc) from exc

    names_by_id = {t["id"]: t["name"] for t in untagged}
    choices = own.keys() | suggested.keys()
    results: list[TagSuggestionModel] = []

    def _persist_suggestions():
        # PB-132: in a thread, so a slow DB call cannot stop the whole API.
        with get_session() as session:
            state = locked_state(session, engagement_id, stream_type)
            meta = dict(state.element_meta or {})
            for item in payload.get("suggestions", []):
                task_id = item.get("taskId")
                if task_id not in names_by_id:
                    continue  # hallucinated or already-tagged id — drop
                suggestion = {
                    "functionUnit": item["functionUnit"],
                    "systems": [s for s in item.get("systems", []) if s in choices][:2],
                    "rationale": item.get("rationale", ""),
                    "source": source,
                }
                entry = dict(meta.get(task_id, {}))
                entry["aiSuggestion"] = suggestion
                meta[task_id] = entry
                results.append(
                    TagSuggestionModel(
                        task_id=task_id,
                        task_name=names_by_id[task_id],
                        function_unit=suggestion["functionUnit"],
                        systems=suggestion["systems"],
                        rationale=suggestion["rationale"],
                    )
                )
            state.element_meta = meta
            state.updated_at = now_iso()
            session.add(state)
            record_audit(
                session,
                actor,
                action="agent.process_tags_drafted",
                artefact_type="process_state",
                artefact_id=f"{engagement_id}/{stream_type}",
                engagement_id=engagement_id,
                detail={
                    "streamType": stream_type,
                    "source": source,
                    "suggested": len(results),
                    "untagged": len(untagged),
                },
            )
            session.commit()

    await asyncio.to_thread(_persist_suggestions)

    return TagsResultModel(
        engagement_id=engagement_id,
        stream_type=stream_type,
        suggestions=results,
        source=source,
    )


# ---------------------------------------------------------------------------
# Agent: draft ontology links (class↔BPMN links + thesaurus concept mappings)

LINKS_SCHEMA = {
    "type": "object",
    "properties": {
        "bpmnLinks": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "classUri": {"type": "string"},
                    "taskId": {"type": "string"},
                    "rationale": {"type": "string"},
                },
                "required": ["classUri", "taskId", "rationale"],
                "additionalProperties": False,
            },
        },
        "conceptMappings": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "classUri": {"type": "string"},
                    "conceptUri": {"type": "string"},
                    "rationale": {"type": "string"},
                },
                "required": ["classUri", "conceptUri", "rationale"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["bpmnLinks", "conceptMappings"],
    "additionalProperties": False,
}

LINKS_SYSTEM_PROMPT = """You are a transformation consultant's ontology \
alignment agent. Given the OWL classes of a value stream, the BPMN process \
steps, and candidate standard-framework thesaurus concepts per class, \
propose:

1. bpmnLinks — pairs where a class clearly corresponds to an unlinked \
process step (same activity, different wording counts).
2. conceptMappings — for classes with no mapped concept, the single best \
candidate concept, chosen ONLY from that class's listed candidates. Skip \
the class if no candidate is a genuine semantic match.

Rules: use the given classUri/taskId/conceptUri values verbatim; never \
invent identifiers; one short verifiable rationale each. These are DRAFTS — \
a consultant applies or dismisses each one."""


class LinkProposalModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    class_uri: str = Field(alias="classUri")
    class_label: str = Field(alias="classLabel")
    task_id: str = Field(alias="taskId")
    task_name: str = Field(alias="taskName")
    rationale: str


class ConceptProposalModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    class_uri: str = Field(alias="classUri")
    class_label: str = Field(alias="classLabel")
    concept_uri: str = Field(alias="conceptUri")
    concept_label: str = Field(alias="conceptLabel")
    rationale: str


class LinksResultModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    engagement_id: str = Field(alias="engagementId")
    stream_type: str = Field(alias="streamType")
    bpmn_links: list[LinkProposalModel] = Field(alias="bpmnLinks")
    concept_mappings: list[ConceptProposalModel] = Field(alias="conceptMappings")
    source: str


@router.post(
    "/{engagement_id}/{stream_type}/draft-ontology-links",
    response_model=LinksResultModel,
)
async def draft_ontology_links(
    engagement_id: str, stream_type: str, actor: Actor = ConsultantDep
) -> LinksResultModel:
    """Propose class↔step links and thesaurus mappings. Nothing is written
    to Fuseki — the consultant applies each proposal through the existing
    verified link/map endpoints, or dismisses it."""
    return await _run_draft_ontology_links(engagement_id, stream_type, actor)


async def _run_draft_ontology_links(
    engagement_id: str,
    stream_type: str,
    actor: Actor,
    *,
    allow_empty: bool = False,
) -> LinksResultModel:
    validate_stream_or_custom(stream_type)

    def _load_links_context():
        # PB-132: in a thread, so a slow DB call cannot stop the whole API.
        with get_session() as session:
            engagement = session.get(EngagementRow, engagement_id)
            if not engagement:
                raise HTTPException(status_code=404, detail="Engagement not found")
            industry = engagement.industry
            state = session.get(ProcessStateRow, (engagement_id, stream_type))
            tasks = extract_tasks(state.bpmn_xml) if state else []
            return industry, tasks

    industry, tasks = await asyncio.to_thread(_load_links_context)

    try:
        classes = await fuseki.fetch_graph(fuseki.graph_uri(engagement_id, stream_type))
    except Exception as exc:
        raise HTTPException(
            status_code=502, detail=f"Ontology graph unavailable: {exc}"
        ) from exc
    if not classes:
        if allow_empty:
            return LinksResultModel(
                engagement_id=engagement_id,
                stream_type=stream_type,
                bpmn_links=[],
                concept_mappings=[],
                source="none",
            )
        raise HTTPException(
            status_code=409, detail="Initialize the ontology graph first."
        )

    linked_elements = {el for c in classes for el in c.get("linkedBpmnElements", [])}
    unlinked_tasks = [t for t in tasks if t["id"] not in linked_elements]
    unmapped_classes = [c for c in classes if not c.get("mappedConcepts")]

    # Ground concept candidates in real thesaurus search results
    framework = "etom" if industry == "telecom" else "apqc"
    candidates: dict[str, list[dict]] = {}
    for owl_class in unmapped_classes[:12]:
        try:
            hits = await fuseki.search_thesaurus(framework, owl_class["label"], limit=3)
        except Exception:
            hits = []
        if hits:
            candidates[owl_class["uri"]] = [
                {"uri": h["uri"], "label": h["label"]} for h in hits
            ]

    lines = [f"Industry: {industry} · Value stream: {stream_type.upper()}", ""]
    lines.append("OWL classes (uri · label · linked steps · mapped concepts):")
    for c in classes:
        lines.append(
            f"- {c['uri']} · {c['label']} · linked={c.get('linkedBpmnElements') or 'none'}"
            f" · mapped={'yes' if c.get('mappedConcepts') else 'no'}"
        )
    lines.append("")
    lines.append("Unlinked BPMN steps (taskId · name):")
    for t in unlinked_tasks:
        lines.append(f"- {t['id']} · {t['name']}")
    lines.append("")
    if candidates:
        lines.append(f"Thesaurus candidates ({framework}) per unmapped class:")
        for uri, hits in candidates.items():
            lines.append(f"- class {uri}:")
            for h in hits:
                lines.append(f"    · {h['uri']} · {h['label']}")

    try:
        payload, source = await generate_json(
            LINKS_SYSTEM_PROMPT, "\n".join(lines), LINKS_SCHEMA, max_tokens=8192
        )
    except LlmUnavailable as exc:
        raise _model_unavailable("Data-model links", exc) from exc

    class_labels = {c["uri"]: c["label"] for c in classes}
    task_names = {t["id"]: t["name"] for t in unlinked_tasks}
    candidate_labels = {
        (uri, h["uri"]): h["label"] for uri, hits in candidates.items() for h in hits
    }

    bpmn_links = [
        LinkProposalModel(
            class_uri=item["classUri"],
            class_label=class_labels[item["classUri"]],
            task_id=item["taskId"],
            task_name=task_names[item["taskId"]],
            rationale=item.get("rationale", ""),
        )
        for item in payload.get("bpmnLinks", [])
        if item.get("classUri") in class_labels and item.get("taskId") in task_names
    ]
    concept_mappings = [
        ConceptProposalModel(
            class_uri=item["classUri"],
            class_label=class_labels[item["classUri"]],
            concept_uri=item["conceptUri"],
            concept_label=candidate_labels[(item["classUri"], item["conceptUri"])],
            rationale=item.get("rationale", ""),
        )
        for item in payload.get("conceptMappings", [])
        if (item.get("classUri"), item.get("conceptUri")) in candidate_labels
    ]

    def _record_drafted():
        # PB-132: in a thread, so a slow DB call cannot stop the whole API.
        with get_session() as session:
            record_audit(
                session,
                actor,
                action="agent.ontology_links_drafted",
                artefact_type="ontology_graph",
                artefact_id=f"{engagement_id}/{stream_type}",
                engagement_id=engagement_id,
                detail={
                    "streamType": stream_type,
                    "source": source,
                    "bpmnLinks": len(bpmn_links),
                    "conceptMappings": len(concept_mappings),
                },
            )
            session.commit()

    await asyncio.to_thread(_record_drafted)

    return LinksResultModel(
        engagement_id=engagement_id,
        stream_type=stream_type,
        bpmn_links=bpmn_links,
        concept_mappings=concept_mappings,
        source=source,
    )


EDIT_OPS = ["add", "remove", "rename", "reorder"]

BPMN_EDITS_SCHEMA = {
    "type": "object",
    "properties": {
        "proposals": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "op": {"type": "string", "enum": EDIT_OPS},
                    "taskId": {"type": ["string", "null"]},
                    "afterTaskId": {"type": ["string", "null"]},
                    "name": {"type": ["string", "null"]},
                    "rationale": {"type": "string"},
                },
                "required": ["op", "taskId", "afterTaskId", "name", "rationale"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["proposals"],
    "additionalProperties": False,
}

BPMN_EDITS_SYSTEM_PROMPT = """You are a transformation consultant's BPMN \
editing agent. Review the current process map, process tags, open stakeholder \
comments, and stated gaps. Propose a SMALL set of BPMN step edits that would \
improve clarity or close real workflow gaps.

Rules:
- Return at most 10 proposals.
- Use only these ops: add, remove, rename, reorder.
- Use the exact taskId / afterTaskId values from the provided BPMN tasks; \
never invent ids.
- add: leave taskId null, provide name, and optionally afterTaskId (null = \
insert first).
- remove: provide taskId only.
- rename: provide taskId and name.
- reorder: provide taskId and afterTaskId (or null to move first).
- Each rationale must mention concrete evidence from the map, comment, or gap.
- These are DRAFTS for human verification. Do not assume changes are applied."""


class BpmnEditProposalModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    op: Literal["add", "remove", "rename", "reorder"]
    task_id: str | None = Field(default=None, alias="taskId")
    after_task_id: str | None = Field(default=None, alias="afterTaskId")
    name: str | None = None
    rationale: str


class DraftBpmnEditsResultModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    engagement_id: str = Field(alias="engagementId")
    stream_type: str = Field(alias="streamType")
    proposals: list[BpmnEditProposalModel]
    source: str


def _trim_agent_text(value: str, limit: int = 180) -> str:
    compact = " ".join(value.split())
    if len(compact) <= limit:
        return compact
    return compact[: limit - 1].rstrip() + "…"


def _build_bpmn_edits_context(
    industry: str,
    stream_type: str,
    tasks: list[dict],
    element_meta: dict,
    comments: list[CommentRow],
    teleology_rows: list[TeleologyRowDB],
    *,
    linear: bool,
) -> str:
    lines = [f"Industry: {industry} · Value stream: {stream_type.upper()}"]
    lines.append(
        "Structure: linear"
        if linear
        else "Structure: non-linear (only rename proposals can be auto-applied)."
    )
    lines.append("")
    lines.append("Current BPMN tasks (taskId · name · function unit · systems):")
    for task in tasks:
        meta = element_meta.get(task["id"], {})
        lines.append(
            f"- {task['id']} · {task['name']} · "
            f"function={meta.get('functionUnit') or 'UNTAGGED'} · "
            f"systems={', '.join(meta.get('systems', [])) or 'NONE'}"
        )

    if comments:
        lines.append("")
        lines.append("Open stakeholder comments:")
        for comment in comments[:8]:
            lines.append(
                f"- {comment.target_label}: {_trim_agent_text(comment.body)} "
                f"({comment.author_name}/{comment.role})"
            )

    gaps = [
        _trim_agent_text(gap)
        for row in teleology_rows
        for gap in (row.gaps or [])
        if isinstance(gap, str) and gap.strip()
    ]
    if gaps:
        lines.append("")
        lines.append("Known teleology gaps:")
        for gap in gaps[:8]:
            lines.append(f"- {gap}")

    return "\n".join(lines)


def _normalize_bpmn_edit_proposals(
    raw_items: list[dict],
    *,
    valid_task_ids: set[str],
    linear: bool,
) -> list[BpmnEditProposalModel]:
    proposals: list[BpmnEditProposalModel] = []
    for item in raw_items:
        op = item.get("op")
        rationale = str(item.get("rationale") or "").strip()
        if op not in EDIT_OPS or not rationale:
            continue
        if not linear and op != "rename":
            continue

        task_id = item.get("taskId")
        after_task_id = item.get("afterTaskId")
        name = item.get("name")

        if task_id is not None and task_id not in valid_task_ids:
            continue
        if after_task_id is not None and after_task_id not in valid_task_ids:
            continue

        if op == "add":
            clean_name = str(name or "").strip()
            if not clean_name:
                continue
            proposals.append(
                BpmnEditProposalModel(
                    op=op,
                    task_id=None,
                    after_task_id=after_task_id,
                    name=clean_name,
                    rationale=rationale,
                )
            )
            continue

        if op == "remove":
            if task_id is None:
                continue
            proposals.append(
                BpmnEditProposalModel(
                    op=op,
                    task_id=task_id,
                    after_task_id=None,
                    name=None,
                    rationale=rationale,
                )
            )
            continue

        if op == "rename":
            clean_name = str(name or "").strip()
            if task_id is None or not clean_name:
                continue
            proposals.append(
                BpmnEditProposalModel(
                    op=op,
                    task_id=task_id,
                    after_task_id=None,
                    name=clean_name,
                    rationale=rationale,
                )
            )
            continue

        if task_id is None:
            continue
        proposals.append(
            BpmnEditProposalModel(
                op=op,
                task_id=task_id,
                after_task_id=after_task_id,
                name=None,
                rationale=rationale,
            )
        )

    return proposals[:10]


@router.post(
    "/{engagement_id}/{stream_type}/draft-bpmn-edits",
    response_model=DraftBpmnEditsResultModel,
)
async def draft_bpmn_edits(
    engagement_id: str, stream_type: str, actor: Actor = ConsultantDep
) -> DraftBpmnEditsResultModel:
    validate_stream_or_custom(stream_type)

    def _load_edit_context():
        # PB-132: in a thread, so a slow DB call cannot stop the whole API.
        with get_session() as session:
            engagement = session.get(EngagementRow, engagement_id)
            if not engagement:
                raise HTTPException(status_code=404, detail="Engagement not found")
            state = session.get(ProcessStateRow, (engagement_id, stream_type))
            if not state:
                raise HTTPException(
                    status_code=409,
                    detail="Load the stream baseline and open the process map first.",
                )
            tasks = extract_tasks(state.bpmn_xml)
            element_meta = with_names(session, engagement_id, state.element_meta)
            comments = session.exec(
                select(CommentRow).where(
                    CommentRow.engagement_id == engagement_id,
                    CommentRow.stream_type == stream_type,
                    CommentRow.resolved.is_(False),
                )
            ).all()
            teleology_rows = session.exec(
                select(TeleologyRowDB).where(
                    TeleologyRowDB.engagement_id == engagement_id,
                    TeleologyRowDB.stream_type == stream_type,
                )
            ).all()
            return engagement, state, tasks, element_meta, comments, teleology_rows

    (
        engagement,
        state,
        tasks,
        element_meta,
        comments,
        teleology_rows,
    ) = await asyncio.to_thread(_load_edit_context)

    linear = is_linear_process(state.bpmn_xml)
    user_prompt = _build_bpmn_edits_context(
        engagement.industry,
        stream_type,
        tasks,
        element_meta,
        comments,
        teleology_rows,
        linear=linear,
    )

    try:
        payload, source = await generate_json(
            BPMN_EDITS_SYSTEM_PROMPT,
            user_prompt,
            BPMN_EDITS_SCHEMA,
            max_tokens=8192,
        )
    except LlmUnavailable as exc:
        raise _model_unavailable("Diagram edits", exc) from exc

    proposals = _normalize_bpmn_edit_proposals(
        payload.get("proposals", []),
        valid_task_ids={task["id"] for task in tasks},
        linear=linear,
    )

    def _record_drafted():
        # PB-132: in a thread, so a slow DB call cannot stop the whole API.
        with get_session() as session:
            record_audit(
                session,
                actor,
                action="agent.bpmn_edits_drafted",
                artefact_type="process_state",
                artefact_id=f"{engagement_id}/{stream_type}",
                engagement_id=engagement_id,
                detail={
                    "streamType": stream_type,
                    "source": source,
                    "proposed": len(proposals),
                    "linear": linear,
                },
            )
            session.commit()

    await asyncio.to_thread(_record_drafted)

    return DraftBpmnEditsResultModel(
        engagement_id=engagement_id,
        stream_type=stream_type,
        proposals=proposals,
        source=source,
    )


@router.post(
    "/{engagement_id}/{stream_type}/apply-bpmn-edit",
    response_model=ProcessStateModel,
)
def apply_bpmn_edit(
    engagement_id: str,
    stream_type: str,
    payload: BpmnEditProposalModel,
    actor: Actor = ConsultantDep,
) -> ProcessStateModel:
    validate_stream_or_custom(stream_type)

    with get_session() as session:
        engagement = session.get(EngagementRow, engagement_id)
        if not engagement:
            raise HTTPException(status_code=404, detail="Engagement not found")
        state = locked_state(session, engagement_id, stream_type)
        if not state:
            raise HTTPException(
                status_code=409,
                detail="Load the stream baseline and open the process map first.",
            )

        try:
            updated_xml, updated_meta = apply_bpmn_op(
                state.bpmn_xml,
                dict(state.element_meta or {}),
                payload.model_dump(by_alias=True, exclude_none=True),
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

        state.bpmn_xml = updated_xml
        state.element_meta = updated_meta
        state.updated_at = now_iso()
        session.add(state)
        record_audit(
            session,
            actor,
            action="agent.bpmn_edit_applied",
            artefact_type="process_state",
            artefact_id=f"{engagement_id}/{stream_type}",
            engagement_id=engagement_id,
            detail={
                "streamType": stream_type,
                "op": payload.op,
                "taskId": payload.task_id,
                "afterTaskId": payload.after_task_id,
                "name": payload.name,
                "rationale": payload.rationale,
            },
        )
        session.commit()
        session.refresh(state)
        return ProcessStateModel.from_row(state)


def _cron_actor() -> Actor:
    return Actor(id="cron", name="Cron", role="consultant", function_units=[])


async def _run_scheduled_job(row: AgentScheduleRow, actor: Actor) -> str | None:
    if row.job_type == "process-tags":
        result = await _run_draft_process_tags(
            row.engagement_id, row.stream_type, actor
        )
        return f"{len(result.suggestions)} suggestions"
    if row.job_type == "ontology-links":
        result = await _run_draft_ontology_links(
            row.engagement_id,
            row.stream_type,
            actor,
            allow_empty=True,
        )
        if result.source == "none":
            return "No ontology graph; no-op"
        return (
            f"{len(result.bpmn_links)} BPMN links, "
            f"{len(result.concept_mappings)} concept mappings"
        )
    raise HTTPException(status_code=400, detail=f"Unsupported job type: {row.job_type}")


@router.post("/run-due", response_model=RunDueResponseModel)
async def run_due(
    x_ots_cron_secret: str | None = Header(default=None, alias="X-OTS-Cron-Secret"),
) -> RunDueResponseModel:
    require_cron_secret(x_ots_cron_secret)

    now = datetime.now(UTC)
    actor = _cron_actor()
    results: list[RunDueResultModel] = []
    succeeded = 0
    failed = 0
    skipped = 0

    # PB-132: the session used to stay open, on the event loop, across every
    # scheduled model job. Now: load and detach the due rows in a thread, run
    # the jobs on the loop, then merge, audit and commit once in a thread.
    def _load_due() -> list[AgentScheduleRow]:
        with get_session() as session:
            due = list(select_due_schedules(session, now=now, limit=20))
            for row in due:
                session.expunge(row)
            return due

    rows = await asyncio.to_thread(_load_due)
    outcomes: list[tuple[AgentScheduleRow, str, str | None]] = []
    for row in rows:
        status: str
        detail: str | None = None

        if row.job_type not in JOB_TYPES:
            status = "failed"
            detail = f"Unsupported job type: {row.job_type}"
            mark_run_failure(row, now)
            failed += 1
        elif is_within_floor(row, now):
            status = "skipped"
            detail = "Skipped within 5-minute floor"
            skipped += 1
        else:
            try:
                detail = await _run_scheduled_job(row, actor)
                mark_run_success(row, now)
                status = "succeeded"
                succeeded += 1
            except HTTPException as exc:
                mark_run_failure(row, now)
                status = "failed"
                detail = str(exc.detail)
                failed += 1
            except Exception as exc:
                mark_run_failure(row, now)
                status = "failed"
                detail = str(exc)
                failed += 1

        outcomes.append((row, status, detail))
        results.append(
            RunDueResultModel(
                id=row.id,
                engagement_id=row.engagement_id,
                stream_type=row.stream_type,
                job_type=row.job_type,
                status=status,
                detail=detail,
            )
        )

    def _persist_runs() -> None:
        with get_session() as session:
            for row, status, detail in outcomes:
                session.merge(row)
                record_audit(
                    session,
                    actor,
                    action="agent.schedule_run",
                    artefact_type="agent_schedule",
                    artefact_id=row.id,
                    engagement_id=row.engagement_id,
                    detail={
                        "streamType": row.stream_type,
                        "jobType": row.job_type,
                        "status": status,
                        "detail": detail,
                    },
                )
            session.commit()

    await asyncio.to_thread(_persist_runs)

    return RunDueResponseModel(
        processed=len(results),
        succeeded=succeeded,
        failed=failed,
        skipped=skipped,
        results=results,
    )
