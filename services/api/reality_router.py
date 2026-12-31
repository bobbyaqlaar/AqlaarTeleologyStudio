"""Reality ↔ Objectives compare payload for one engagement stream.

Joins disk baseline BPMN, current Postgres process state, Fuseki ontology
(with goal links), teleology rows, and a single-stream alignment slice.
"""

from __future__ import annotations

import asyncio
from alignment_router import build_alignment_stream_slice
from audit import Actor, ActorDep
from bpmn_utils import extract_tasks
from db import get_session
from db_models import EngagementRow, ProcessStateRow, TeleologyRowDB, ValueStreamRow
from fastapi import APIRouter, Depends, HTTPException

from membership import gate_engagement_access
from fuseki_client import FusekiClient
from fuseki_safe import fetch_graph_or_empty
from inventory_store import with_names
from pydantic import BaseModel, ConfigDict, Field
from sqlmodel import select
from stream_ids import is_custom_stream_type, validate_stream_or_custom

router = APIRouter(
    prefix="/api/v1/reality",
    tags=["reality"],
    dependencies=[Depends(gate_engagement_access)],
)
fuseki = FusekiClient()


def _reality_baseline_industry(engagement: EngagementRow, stream_type: str) -> str:
    """Copied streams use sourceIndustry for disk baseline; else engagement.industry."""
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


def _goals_from_teleology_row(row: TeleologyRowDB) -> list[str]:
    goals = [g for g in (row.goals or []) if isinstance(g, str) and g.strip()]
    if goals:
        return goals
    statements: list[str] = []
    for item in row.objectives or []:
        if isinstance(item, dict):
            statement = str(item.get("statement") or "").strip()
            if statement:
                statements.append(statement)
    return statements


class RealityStepModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    id: str
    name: str
    function_unit: str | None = Field(default=None, alias="functionUnit")
    systems: list[str] = Field(default_factory=list)
    label_override: str | None = Field(default=None, alias="labelOverride")
    linked_class_uris: list[str] = Field(default_factory=list, alias="linkedClassUris")
    linked_goal_row_ids: list[str] = Field(
        default_factory=list, alias="linkedGoalRowIds"
    )


class RealityClassModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    uri: str
    label: str
    function_unit: str | None = Field(default=None, alias="functionUnit")
    linked_bpmn_elements: list[str] = Field(
        default_factory=list, alias="linkedBpmnElements"
    )
    supported_goal_ids: list[str] = Field(
        default_factory=list, alias="supportedGoalIds"
    )


class ObjectiveRowModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    id: str
    function_unit: str | None = Field(default=None, alias="functionUnit")
    goals: list[str]
    gaps: list[str]
    ambitions: list[str]
    approval_status: str = Field(alias="approvalStatus")
    implementing_step_ids: list[str] = Field(
        default_factory=list, alias="implementingStepIds"
    )
    implementing_class_uris: list[str] = Field(
        default_factory=list, alias="implementingClassUris"
    )


class DiffModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    added_step_ids: list[str] = Field(alias="addedStepIds")
    removed_step_ids: list[str] = Field(alias="removedStepIds")
    changed_step_ids: list[str] = Field(alias="changedStepIds")
    unlinked_to_objectives: int = Field(alias="unlinkedToObjectives")
    customised: bool
    teleology_recorded: bool = Field(alias="teleologyRecorded")


class AlignmentSliceModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    stream_score: int = Field(alias="streamScore")
    unit_scores: dict[str, int] = Field(alias="unitScores")


class RealityReportModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    engagement_id: str = Field(alias="engagementId")
    stream_type: str = Field(alias="streamType")
    industry: str
    baseline: list[RealityStepModel]
    reality: list[RealityStepModel]
    classes: list[RealityClassModel]
    objectives: list[ObjectiveRowModel]
    diff: DiffModel
    alignment: AlignmentSliceModel


def _baseline_steps(industry: str, stream_type: str) -> list[RealityStepModel]:
    bpmn_path = fuseki.baseline_path(stream_type, industry).with_suffix(".bpmn")
    if not bpmn_path.exists():
        return []
    tasks = extract_tasks(bpmn_path.read_text(encoding="utf-8"))
    return [
        RealityStepModel(id=t["id"], name=t["name"], function_unit=None, systems=[])
        for t in tasks
    ]


def _reality_steps(
    tasks: list[dict[str, str]],
    element_meta: dict,
    classes: list[dict],
) -> list[RealityStepModel]:
    class_by_step: dict[str, list[str]] = {}
    goals_by_step: dict[str, set[str]] = {}
    for owl in classes:
        for bpmn_id in owl.get("linkedBpmnElements") or []:
            class_by_step.setdefault(bpmn_id, []).append(owl["uri"])
            for goal_id in owl.get("supportsGoals") or []:
                goals_by_step.setdefault(bpmn_id, set()).add(goal_id)

    steps: list[RealityStepModel] = []
    for task in tasks:
        meta = element_meta.get(task["id"], {}) or {}
        steps.append(
            RealityStepModel(
                id=task["id"],
                name=task["name"],
                function_unit=meta.get("functionUnit"),
                systems=list(meta.get("systems") or []),
                label_override=meta.get("label"),
                linked_class_uris=class_by_step.get(task["id"], []),
                linked_goal_row_ids=sorted(goals_by_step.get(task["id"], set())),
            )
        )
    return steps


def compare_to_baseline(
    baseline: list[RealityStepModel],
    reality: list[RealityStepModel],
    *,
    customised: bool,
) -> tuple[list[RealityStepModel], list[str], list[str], list[str]]:
    """Return the picture to show, then added, removed, and changed ids.

    An unstored process is the baseline. That is not a list of removals.
    """
    if not customised:
        return list(baseline), [], [], []

    baseline_by_id = {step.id: step for step in baseline}
    reality_by_id = {step.id: step for step in reality}
    added = sorted(set(reality_by_id) - set(baseline_by_id))
    removed = sorted(set(baseline_by_id) - set(reality_by_id))
    changed: list[str] = []
    for step_id in set(baseline_by_id) & set(reality_by_id):
        base = baseline_by_id[step_id]
        current = reality_by_id[step_id]
        display_name = current.label_override or current.name
        if (
            display_name != base.name
            or bool(current.systems)
            or current.function_unit is not None
        ):
            changed.append(step_id)
    return reality, added, removed, sorted(set(changed))


def teleology_was_recorded(objectives: list[ObjectiveRowModel]) -> bool:
    """True only when an objective has goals, gaps, or ambitions."""
    return any(obj.goals or obj.gaps or obj.ambitions for obj in objectives)


def _class_models(classes: list[dict]) -> list[RealityClassModel]:
    result: list[RealityClassModel] = []
    for owl in classes:
        result.append(
            RealityClassModel(
                uri=owl["uri"],
                label=owl.get("label") or owl["uri"],
                function_unit=owl.get("functionUnit"),
                linked_bpmn_elements=list(owl.get("linkedBpmnElements") or []),
                supported_goal_ids=list(owl.get("supportsGoals") or []),
            )
        )
    return result


@router.get("/{engagement_id}/{stream_type}", response_model=RealityReportModel)
async def get_reality_report(
    engagement_id: str, stream_type: str, actor: Actor = ActorDep
) -> RealityReportModel:
    validate_stream_or_custom(stream_type)

    def _load():
        # PB-132: in a thread, so a slow DB call cannot stop the whole API.
        with get_session() as session:
            engagement = session.get(EngagementRow, engagement_id)
            if not engagement:
                raise HTTPException(status_code=404, detail="Engagement not found")

            stream = session.exec(
                select(ValueStreamRow).where(
                    ValueStreamRow.engagement_id == engagement_id,
                    ValueStreamRow.type == stream_type,
                )
            ).first()
            if not stream or not stream.baseline_loaded:
                raise HTTPException(
                    status_code=409,
                    detail="Load the stream baseline before opening Reality",
                )

            industry = _reality_baseline_industry(engagement, stream_type)
            state = session.get(ProcessStateRow, (engagement_id, stream_type))
            teleology_rows = session.exec(
                select(TeleologyRowDB).where(
                    TeleologyRowDB.engagement_id == engagement_id,
                    TeleologyRowDB.stream_type == stream_type,
                )
            ).all()
            for row in teleology_rows:
                session.expunge(row)

            customised = state is not None
            bpmn_xml = state.bpmn_xml if state else ""
            element_meta = with_names(
                session, engagement_id, state.element_meta if state else None
            )
            return industry, customised, bpmn_xml, element_meta, teleology_rows

    (
        industry,
        customised,
        bpmn_xml,
        element_meta,
        teleology_rows,
    ) = await asyncio.to_thread(_load)

    # Custom processes have no disk baseline template — empty baseline pane.
    baseline = (
        []
        if is_custom_stream_type(stream_type)
        else _baseline_steps(industry, stream_type)
    )
    tasks = extract_tasks(bpmn_xml) if bpmn_xml else []
    classes_raw = await fetch_graph_or_empty(fuseki, engagement_id, stream_type)

    reality = _reality_steps(tasks, element_meta, classes_raw)
    class_models = _class_models(classes_raw)

    goal_to_classes: dict[str, list[str]] = {}
    goal_to_steps: dict[str, set[str]] = {}
    for owl in class_models:
        for goal_id in owl.supported_goal_ids:
            goal_to_classes.setdefault(goal_id, []).append(owl.uri)
            for step_id in owl.linked_bpmn_elements:
                goal_to_steps.setdefault(goal_id, set()).add(step_id)

    unit_to_steps: dict[str | None, list[str]] = {}
    for step in reality:
        unit_to_steps.setdefault(step.function_unit, []).append(step.id)

    objectives: list[ObjectiveRowModel] = []
    for row in teleology_rows:
        implementing_steps = sorted(
            set(goal_to_steps.get(row.id, set()))
            | set(unit_to_steps.get(row.function_unit, []))
        )
        objectives.append(
            ObjectiveRowModel(
                id=row.id,
                function_unit=row.function_unit,
                goals=_goals_from_teleology_row(row),
                gaps=list(row.gaps or []),
                ambitions=list(row.ambitions or []),
                approval_status=row.approval_status,
                implementing_step_ids=implementing_steps,
                implementing_class_uris=goal_to_classes.get(row.id, []),
            )
        )

    reality, added, removed, changed = compare_to_baseline(
        baseline,
        reality,
        customised=customised,
    )

    unlinked = sum(
        1
        for step in reality
        if step.function_unit
        and not step.linked_goal_row_ids
        and not any(
            step.id in obj.implementing_step_ids
            for obj in objectives
            if obj.function_unit == step.function_unit
            and (obj.goals or obj.gaps or obj.ambitions)
        )
    )

    stream_align = await build_alignment_stream_slice(engagement_id, stream_type)
    unit_scores: dict[str, int] = {}
    stream_score = 0
    if stream_align:
        scores = [u.score for u in stream_align.units]
        stream_score = round(sum(scores) / len(scores)) if scores else 0
        for unit in stream_align.units:
            key = unit.function_unit or "_stream"
            unit_scores[key] = unit.score

    return RealityReportModel(
        engagement_id=engagement_id,
        stream_type=stream_type,
        industry=industry,
        baseline=baseline,
        reality=reality,
        classes=class_models,
        objectives=objectives,
        diff=DiffModel(
            added_step_ids=added,
            removed_step_ids=removed,
            changed_step_ids=changed,
            unlinked_to_objectives=unlinked,
            customised=customised,
            teleology_recorded=teleology_was_recorded(objectives),
        ),
        alignment=AlignmentSliceModel(
            stream_score=stream_score,
            unit_scores=unit_scores,
        ),
    )
