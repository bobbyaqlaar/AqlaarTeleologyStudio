"""Process state persistence (Postgres). BPMN XML + per-element meta
(functionUnit, systems). On first load the state seeds from the generated
industry baseline .bpmn (falling back across industries to generic)."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from audit import Actor, ActorDep, record_audit
from db import get_session, now_iso
from db_models import EngagementRow, ProcessStateRow
from fuseki_client import FusekiClient
from scope import ConsultantDep, require_consultant, require_edit_element
from stream_ids import validate_stream

router = APIRouter(prefix="/api/v1/process", tags=["process"])
fuseki = FusekiClient()


class ProcessStateModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    engagement_id: str = Field(alias="engagementId")
    stream_type: str = Field(alias="streamType")
    bpmn_xml: str = Field(alias="bpmnXml")
    element_meta: dict = Field(alias="elementMeta")


class SaveXmlRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    bpmn_xml: str = Field(alias="bpmnXml")


class ElementMetaRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    function_unit: str | None = Field(default=None, alias="functionUnit")
    systems: list[str] | None = None
    # Optional display label override (stakeholder-safe; avoids full XML edit)
    label: str | None = None
    # AI tag proposal (draft-then-verify): send null to clear on accept/dismiss
    ai_suggestion: dict | None = Field(default=None, alias="aiSuggestion")


def _to_model(row: ProcessStateRow) -> ProcessStateModel:
    return ProcessStateModel(
        engagement_id=row.engagement_id,
        stream_type=row.stream_type,
        bpmn_xml=row.bpmn_xml,
        element_meta=row.element_meta or {},
    )


def _ensure_state(session, engagement_id: str, stream_type: str) -> ProcessStateRow:
    row = session.get(ProcessStateRow, (engagement_id, stream_type))
    if row:
        return row

    engagement = session.get(EngagementRow, engagement_id)
    if not engagement:
        raise HTTPException(status_code=404, detail="Engagement not found")

    bpmn_path = fuseki.baseline_path(stream_type, engagement.industry).with_suffix(
        ".bpmn"
    )
    if not bpmn_path.exists():
        raise HTTPException(
            status_code=404,
            detail=f"Baseline BPMN not found for {engagement.industry}/{stream_type}",
        )

    row = ProcessStateRow(
        engagement_id=engagement_id,
        stream_type=stream_type,
        bpmn_xml=bpmn_path.read_text(encoding="utf-8"),
        element_meta={},
        updated_at=now_iso(),
    )
    session.add(row)
    session.commit()
    session.refresh(row)
    return row


def _validate(stream_type: str) -> None:
    validate_stream(stream_type)


@router.get("/{engagement_id}/{stream_type}", response_model=ProcessStateModel)
def get_state(
    engagement_id: str, stream_type: str, actor: Actor = ActorDep
) -> ProcessStateModel:
    _validate(stream_type)
    with get_session() as session:
        return _to_model(_ensure_state(session, engagement_id, stream_type))


@router.put("/{engagement_id}/{stream_type}", response_model=ProcessStateModel)
def save_xml(
    engagement_id: str,
    stream_type: str,
    payload: SaveXmlRequest,
    actor: Actor = ConsultantDep,
) -> ProcessStateModel:
    _validate(stream_type)
    with get_session() as session:
        row = _ensure_state(session, engagement_id, stream_type)
        row.bpmn_xml = payload.bpmn_xml
        row.updated_at = now_iso()
        session.add(row)
        record_audit(
            session,
            actor,
            action="process.xml_saved",
            artefact_type="process_state",
            artefact_id=f"{engagement_id}/{stream_type}",
            engagement_id=engagement_id,
            detail={"streamType": stream_type, "bytes": len(payload.bpmn_xml)},
        )
        session.commit()
        session.refresh(row)
        return _to_model(row)


@router.patch(
    "/{engagement_id}/{stream_type}/elements/{element_id}",
    response_model=ProcessStateModel,
)
def set_element_meta(
    engagement_id: str,
    stream_type: str,
    element_id: str,
    payload: ElementMetaRequest,
    actor: Actor = ActorDep,
) -> ProcessStateModel:
    _validate(stream_type)
    with get_session() as session:
        row = _ensure_state(session, engagement_id, stream_type)
        meta = dict(row.element_meta or {})
        entry = dict(meta.get(element_id, {}))
        current_unit = entry.get("functionUnit")
        require_edit_element(actor, current_unit)

        fields = payload.model_dump(exclude_unset=True, by_alias=False)
        if "function_unit" in fields:
            # Retargeting into/out of another unit also needs scope on the target.
            require_edit_element(actor, payload.function_unit)
            if payload.function_unit:
                entry["functionUnit"] = payload.function_unit
            else:
                entry.pop("functionUnit", None)
        if "systems" in fields:
            if payload.systems:
                entry["systems"] = payload.systems
            else:
                entry.pop("systems", None)
        if "label" in fields:
            if payload.label:
                entry["label"] = payload.label
            else:
                entry.pop("label", None)
        if "ai_suggestion" in fields:
            require_consultant(actor, "Only consultants may set AI tag suggestions")
            if payload.ai_suggestion:
                entry["aiSuggestion"] = payload.ai_suggestion
            else:
                entry.pop("aiSuggestion", None)
        meta[element_id] = entry
        row.element_meta = meta
        row.updated_at = now_iso()
        session.add(row)
        record_audit(
            session,
            actor,
            action="process.element_tagged",
            artefact_type="bpmn_element",
            artefact_id=element_id,
            engagement_id=engagement_id,
            detail={"streamType": stream_type, **entry},
        )
        session.commit()
        session.refresh(row)
        return _to_model(row)
