"""Process state persistence (Postgres). BPMN XML + per-element meta
(functionUnit, systems). On first load the state seeds from the generated
industry baseline .bpmn (falling back across industries to generic)."""

from __future__ import annotations

import asyncio
from xml.sax.saxutils import escape

from audit import Actor, ActorDep, record_audit
from db import get_session, now_iso
from db_models import EngagementRow, ProcessStateRow
from fastapi import APIRouter, Depends, HTTPException

from membership import gate_engagement_access
from fuseki_client import FusekiClient
from pydantic import BaseModel, ConfigDict, Field
from scope import ConsultantDep, require_consultant, require_edit_element
from sqlalchemy.dialects.postgresql import insert
from stream_ids import is_custom_stream_type, validate_stream_or_custom

router = APIRouter(
    prefix="/api/v1/process",
    tags=["process"],
    dependencies=[Depends(gate_engagement_access)],
)
fuseki = FusekiClient()


def _blank_bpmn_xml(stream_type: str, process_name: str) -> str:
    safe_id = "".join(
        ch if ch.isalnum() or ch in ("_", "-") else "_" for ch in stream_type
    )
    safe_name = escape(process_name or stream_type)
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<bpmn:definitions xmlns:bpmn="http://www.omg.org/spec/BPMN/20100524/MODEL"\n'
        '  xmlns:bpmndi="http://www.omg.org/spec/BPMN/20100524/DI"\n'
        '  xmlns:dc="http://www.omg.org/spec/DD/20100524/DC"\n'
        f'  id="Definitions_{safe_id}" targetNamespace="http://ots.local/bpmn/{safe_id}">\n'
        f'  <bpmn:process id="Process_{safe_id}" name="{safe_name}" isExecutable="false">\n'
        f'    <bpmn:startEvent id="StartEvent_{safe_id}" name="Start" />\n'
        "  </bpmn:process>\n"
        f'  <bpmndi:BPMNDiagram id="BPMNDiagram_{safe_id}">\n'
        f'    <bpmndi:BPMNPlane id="BPMNPlane_{safe_id}" bpmnElement="Process_{safe_id}">\n'
        f'      <bpmndi:BPMNShape id="StartEvent_{safe_id}_di" bpmnElement="StartEvent_{safe_id}">\n'
        '        <dc:Bounds x="180" y="160" width="36" height="36" />\n'
        "      </bpmndi:BPMNShape>\n"
        "    </bpmndi:BPMNPlane>\n"
        "  </bpmndi:BPMNDiagram>\n"
        "</bpmn:definitions>\n"
    )


class ProcessStateModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    engagement_id: str = Field(alias="engagementId")
    stream_type: str = Field(alias="streamType")
    bpmn_xml: str = Field(alias="bpmnXml")
    element_meta: dict = Field(alias="elementMeta")
    # Plan S15 — F9. The row's own write stamp, returned so a client can quote
    # it back as a precondition on its next save (see SaveXmlRequest).
    # Required (PB-123): the column is NOT NULL, and a reply without it would
    # let the next save skip the precondition.
    updated_at: str = Field(alias="updatedAt")

    @classmethod
    def from_row(cls, row: ProcessStateRow) -> ProcessStateModel:
        """The only way to build one, so no reply can leave the stamp out."""
        return cls(
            engagement_id=row.engagement_id,
            stream_type=row.stream_type,
            bpmn_xml=row.bpmn_xml,
            element_meta=row.element_meta or {},
            updated_at=row.updated_at,
        )


class SaveXmlRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    bpmn_xml: str = Field(alias="bpmnXml")
    # Plan S15 — F9, optional on purpose. Web and API ship independently
    # (`two-owners-two-cadences`), so a client that predates this field keeps
    # working and keeps last-write-wins; a client that sends it gets 409
    # instead of silently overwriting a newer save. The design's ## Approach
    # states the compatibility window.
    expected_updated_at: str | None = Field(default=None, alias="expectedUpdatedAt")


class ElementMetaRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    function_unit: str | None = Field(default=None, alias="functionUnit")
    systems: list[str] | None = None
    # Optional display label override (stakeholder-safe; avoids full XML edit)
    label: str | None = None
    # AI tag proposal (draft-then-verify): send null to clear on accept/dismiss
    ai_suggestion: dict | None = Field(default=None, alias="aiSuggestion")


def _ensure_state(session, engagement_id: str, stream_type: str) -> ProcessStateRow:
    row = session.get(ProcessStateRow, (engagement_id, stream_type))
    if row:
        return row

    engagement = session.get(EngagementRow, engagement_id)
    if not engagement:
        raise HTTPException(status_code=404, detail="Engagement not found")

    stream_cfg = next(
        (
            item
            for item in (engagement.value_streams_config or [])
            if isinstance(item, dict) and item.get("type") == stream_type
        ),
        None,
    )
    origin = stream_cfg.get("origin") if stream_cfg else None

    if origin == "custom" or is_custom_stream_type(stream_type):
        label = (stream_cfg or {}).get("label") or stream_type
        bpmn_xml = _blank_bpmn_xml(stream_type, str(label))
    else:
        source_industry = (stream_cfg or {}).get(
            "sourceIndustry"
        ) or engagement.industry
        bpmn_path = fuseki.baseline_path(stream_type, str(source_industry)).with_suffix(
            ".bpmn"
        )
        if not bpmn_path.exists():
            raise HTTPException(
                status_code=404,
                detail=f"Baseline BPMN not found for {source_industry}/{stream_type}",
            )
        bpmn_xml = bpmn_path.read_text(encoding="utf-8")

    # Another first visit may be inserting the same row. Wait for it, keep what it
    # stored, and answer with that: the caller quotes its stamp back (PB-164).
    session.execute(
        insert(ProcessStateRow)
        .values(
            engagement_id=engagement_id,
            stream_type=stream_type,
            bpmn_xml=bpmn_xml,
            element_meta={},
            updated_at=now_iso(),
        )
        .on_conflict_do_nothing(index_elements=["engagement_id", "stream_type"])
    )
    session.commit()
    return session.get_one(ProcessStateRow, (engagement_id, stream_type))


def _validate(stream_type: str) -> None:
    validate_stream_or_custom(stream_type)


@router.get("/{engagement_id}/{stream_type}", response_model=ProcessStateModel)
async def get_state(
    engagement_id: str, stream_type: str, actor: Actor = ActorDep
) -> ProcessStateModel:
    del actor  # auth gate only
    _validate(stream_type)

    def _run() -> ProcessStateModel:
        with get_session() as session:
            return ProcessStateModel.from_row(
                _ensure_state(session, engagement_id, stream_type)
            )

    return await asyncio.to_thread(_run)


@router.put("/{engagement_id}/{stream_type}", response_model=ProcessStateModel)
async def save_xml(
    engagement_id: str,
    stream_type: str,
    payload: SaveXmlRequest,
    actor: Actor = ConsultantDep,
) -> ProcessStateModel:
    _validate(stream_type)

    def _run() -> ProcessStateModel:
        with get_session() as session:
            row = _ensure_state(session, engagement_id, stream_type)
            if (
                payload.expected_updated_at is not None
                and payload.expected_updated_at != row.updated_at
            ):
                # Someone else saved between this client's read and its write.
                # 409 rather than a silent overwrite: the caller reloads and
                # decides. Absent the field the write proceeds, which is the
                # compatibility window this slice ships behind.
                raise HTTPException(
                    status_code=409,
                    detail=(
                        "This process map changed since you opened it "
                        f"(stored {row.updated_at}, expected "
                        f"{payload.expected_updated_at}). Reload before saving."
                    ),
                )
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
            return ProcessStateModel.from_row(row)

    return await asyncio.to_thread(_run)


@router.patch(
    "/{engagement_id}/{stream_type}/elements/{element_id}",
    response_model=ProcessStateModel,
)
async def set_element_meta(
    engagement_id: str,
    stream_type: str,
    element_id: str,
    payload: ElementMetaRequest,
    actor: Actor = ActorDep,
) -> ProcessStateModel:
    _validate(stream_type)

    def _run() -> ProcessStateModel:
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
            return ProcessStateModel.from_row(row)

    return await asyncio.to_thread(_run)
