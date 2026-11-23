"""Live LLM gap analysis for process maps.

POST /api/v1/gaps/{engagement}/{stream}/analyze reads the persisted process
state (BPMN XML + element meta) and the engagement's ontology classes, then:

1. always runs deterministic heuristics (missing function tags / systems), and
2. asks the shared LLM module (Claude primary, OpenRouter exception fallback)
   to compare the customized process against the industry baseline and suggest
   gaps — merged after the heuristics. LLM failure degrades to heuristics-only.

Response items match the web app's AiGapSuggestion type.
"""

from __future__ import annotations

from audit import Actor
from bpmn_utils import extract_tasks
from db import get_session
from db_models import EngagementRow, ProcessStateRow
from fastapi import APIRouter, Depends, HTTPException

from membership import gate_engagement_access
from fuseki_client import FusekiClient
from fuseki_safe import fetch_graph_or_empty
from llm import LlmUnavailable, generate_json
from pydantic import BaseModel, ConfigDict, Field
from scope import ConsultantDep
from stream_ids import validate_stream_or_custom

router = APIRouter(
    prefix="/api/v1/gaps",
    tags=["gaps"],
    dependencies=[Depends(gate_engagement_access)],
)
fuseki = FusekiClient()

GAP_SCHEMA = {
    "type": "object",
    "properties": {
        "suggestions": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "severity": {"type": "string", "enum": ["warning", "info"]},
                    "elementId": {"type": ["string", "null"]},
                    "elementLabel": {"type": ["string", "null"]},
                    "message": {"type": "string"},
                },
                "required": ["severity", "elementId", "elementLabel", "message"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["suggestions"],
    "additionalProperties": False,
}

SYSTEM_PROMPT = """You are a business process consultant reviewing a BPMN \
process map that a consultant is customizing with client stakeholders during \
a workshop. The map was seeded from an industry-standard baseline (APQC PCF \
or TM Forum eTOM). Identify gaps concisely and practically:

- steps present in a typical industry process of this kind but missing here
- steps with no owning enterprise system (manual/spreadsheet risk)
- sequencing or hand-off risks between function units
- anything a stakeholder review would likely flag

Rules: at most 6 suggestions, each one sentence, workshop-friendly language. \
Use severity "warning" for likely problems and "info" for observations. Set \
elementId/elementLabel when a suggestion concerns one existing step, else \
null. Do not repeat missing-function-tag issues; those are already flagged \
programmatically."""


class GapSuggestionModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    id: str
    severity: str
    element_id: str | None = Field(default=None, alias="elementId")
    element_label: str | None = Field(default=None, alias="elementLabel")
    message: str


class GapAnalysisResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    suggestions: list[GapSuggestionModel]
    source: str  # "heuristic" | "heuristic+llm" | "heuristic+llm(claude)"


def _heuristics(
    tasks: list[dict[str, str]],
    element_meta: dict,
) -> list[GapSuggestionModel]:
    suggestions: list[GapSuggestionModel] = []
    untagged = 0
    unmapped_systems = 0

    for task in tasks:
        meta = element_meta.get(task["id"], {})
        if not meta.get("functionUnit"):
            untagged += 1
            suggestions.append(
                GapSuggestionModel(
                    id=f"gap-missing-fn-{task['id']}",
                    severity="warning",
                    element_id=task["id"],
                    element_label=task["name"],
                    message=f'"{task["name"]}" is missing a function unit tag.',
                )
            )
        if not meta.get("systems"):
            unmapped_systems += 1

    if untagged == 0:
        suggestions.append(
            GapSuggestionModel(
                id="gap-fn-clear",
                severity="info",
                message="All process steps are tagged. Ready for ontology linking.",
            )
        )
    else:
        suggestions.append(
            GapSuggestionModel(
                id="gap-fn-summary",
                severity="info",
                message=f"{untagged} step(s) need function unit tags before stakeholder review.",
            )
        )

    if tasks and unmapped_systems > 0:
        suggestions.append(
            GapSuggestionModel(
                id="gap-systems-summary",
                severity="info",
                message=f"{unmapped_systems} of {len(tasks)} step(s) have no system mapped yet.",
            )
        )

    return suggestions


def _build_user_prompt(
    stream_type: str,
    industry: str,
    tasks: list[dict[str, str]],
    element_meta: dict,
    ontology_labels: list[str],
) -> str:
    task_lines = []
    for task in tasks:
        meta = element_meta.get(task["id"], {})
        task_lines.append(
            f"- {task['name']} (id={task['id']}, function={meta.get('functionUnit', 'untagged')}, "
            f"systems={', '.join(meta.get('systems', [])) or 'none'})"
        )

    return (
        f"Value stream: {stream_type.upper()} · Industry baseline: {industry}\n\n"
        f"Process steps as customized so far:\n" + "\n".join(task_lines) + "\n\n"
        "Ontology classes in this engagement's knowledge graph:\n"
        + ", ".join(ontology_labels[:60])
    )


def _parse_suggestions(payload: dict) -> list[GapSuggestionModel]:
    suggestions = []
    for index, item in enumerate(payload.get("suggestions", [])):
        suggestions.append(
            GapSuggestionModel(
                id=f"gap-llm-{index}",
                severity=item.get("severity", "info"),
                element_id=item.get("elementId"),
                element_label=item.get("elementLabel"),
                message=item["message"],
            )
        )
    return suggestions


@router.post(
    "/{engagement_id}/{stream_type}/analyze", response_model=GapAnalysisResponse
)
async def analyze(
    engagement_id: str,
    stream_type: str,
    actor: Actor = ConsultantDep,
) -> GapAnalysisResponse:
    del actor  # auth gate only
    validate_stream_or_custom(stream_type)

    with get_session() as session:
        engagement = session.get(EngagementRow, engagement_id)
        if not engagement:
            raise HTTPException(status_code=404, detail="Engagement not found")
        state = session.get(ProcessStateRow, (engagement_id, stream_type))
        if not state:
            raise HTTPException(status_code=404, detail="Process state not found")
        stream_cfg = next(
            (
                item
                for item in (engagement.value_streams_config or [])
                if isinstance(item, dict) and item.get("type") == stream_type
            ),
            None,
        )
        industry = (
            str(stream_cfg["sourceIndustry"])
            if stream_cfg
            and stream_cfg.get("origin") == "copied"
            and stream_cfg.get("sourceIndustry")
            else engagement.industry
        )
        bpmn_xml = state.bpmn_xml
        element_meta = state.element_meta or {}

    tasks = extract_tasks(bpmn_xml)
    suggestions = _heuristics(tasks, element_meta)
    source = "heuristic"

    classes = await fetch_graph_or_empty(fuseki, engagement_id, stream_type)
    labels = [item["label"] for item in classes]

    user_prompt = _build_user_prompt(stream_type, industry, tasks, element_meta, labels)
    try:
        payload, llm_source = await generate_json(
            SYSTEM_PROMPT, user_prompt, GAP_SCHEMA, max_tokens=2048
        )
        llm = _parse_suggestions(payload)
        if llm:
            suggestions.extend(llm)
            source = (
                "heuristic+llm"
                if llm_source == "openrouter"
                else "heuristic+llm(claude)"
            )
    except (
        LlmUnavailable
    ):  # fail-open: LLM down keeps the heuristic suggestions already built
        pass

    return GapAnalysisResponse(suggestions=suggestions, source=source)
