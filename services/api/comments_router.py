"""Process comment persistence (Postgres). JSON matches the web app's
ProcessComment type."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query

from membership import gate_engagement_access, member_ids
from pydantic import BaseModel, ConfigDict, Field
from sqlmodel import select

from audit import Actor, ActorDep, record_audit
from db import get_session
from db_models import CommentRow
from scope import require_consultant, require_edit_unit

router = APIRouter(
    prefix="/api/v1/comments",
    tags=["comments"],
    dependencies=[Depends(gate_engagement_access)],
)


class CommentModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    id: str
    engagement_id: str = Field(alias="engagementId")
    stream_type: str = Field(alias="streamType")
    author_id: str = Field(alias="authorId")
    author_name: str = Field(alias="authorName")
    role: str
    target_type: str = Field(alias="targetType")
    target_id: str = Field(alias="targetId")
    target_label: str = Field(alias="targetLabel")
    function_unit: str | None = Field(default=None, alias="functionUnit")
    body: str
    resolved: bool
    created_at: str = Field(alias="createdAt")


class CreateCommentRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    engagement_id: str = Field(alias="engagementId")
    stream_type: str = Field(alias="streamType")
    # Author fields ignored for identity — ActorDep is source of truth.
    author_id: str | None = Field(default=None, alias="authorId")
    author_name: str | None = Field(default=None, alias="authorName")
    role: str | None = None
    target_type: str = Field(default="bpmn_element", alias="targetType")
    target_id: str = Field(alias="targetId")
    target_label: str = Field(alias="targetLabel")
    function_unit: str | None = Field(default=None, alias="functionUnit")
    body: str
    resolved: bool = False


def _participants(session, engagement_id: str) -> object:
    from db_models import EngagementRow

    engagement = session.get(EngagementRow, engagement_id)
    if engagement is None:
        return []
    return engagement.participants


def _to_model(row: CommentRow) -> CommentModel:
    return CommentModel(
        id=row.id,
        engagement_id=row.engagement_id,
        stream_type=row.stream_type,
        author_id=row.author_id,
        author_name=row.author_name,
        role=row.role,
        target_type=row.target_type,
        target_id=row.target_id,
        target_label=row.target_label,
        function_unit=row.function_unit,
        body=row.body,
        resolved=row.resolved,
        created_at=row.created_at,
    )


@router.get("/{engagement_id}/open", response_model=list[CommentModel])
def list_open(engagement_id: str, actor: Actor = ActorDep) -> list[CommentModel]:
    with get_session() as session:
        rows = session.exec(
            select(CommentRow)
            .where(
                CommentRow.engagement_id == engagement_id,
                CommentRow.resolved.is_(False),
            )
            .order_by(CommentRow.created_at.desc())
        ).all()
        return [_to_model(row) for row in rows]


@router.get("/{engagement_id}/{stream_type}", response_model=list[CommentModel])
def list_comments(
    engagement_id: str,
    stream_type: str,
    target_id: str | None = Query(default=None, alias="targetId"),
    actor: Actor = ActorDep,
) -> list[CommentModel]:
    with get_session() as session:
        query = select(CommentRow).where(
            CommentRow.engagement_id == engagement_id,
            CommentRow.stream_type == stream_type,
        )
        if target_id:
            query = query.where(CommentRow.target_id == target_id)
        rows = session.exec(query.order_by(CommentRow.created_at.asc())).all()
        return [_to_model(row) for row in rows]


@router.post("", response_model=CommentModel)
def create_comment(
    payload: CreateCommentRequest, actor: Actor = ActorDep
) -> CommentModel:
    require_edit_unit(actor, payload.function_unit)
    with get_session() as session:
        row = CommentRow(
            id=f"comment-{uuid.uuid4().hex[:8]}",
            engagement_id=payload.engagement_id,
            stream_type=payload.stream_type,
            author_id=actor.id,
            author_name=actor.name,
            role=actor.role,
            target_type=payload.target_type,
            target_id=payload.target_id,
            target_label=payload.target_label,
            function_unit=payload.function_unit,
            body=payload.body,
            resolved=payload.resolved,
            created_at=datetime.now(timezone.utc).isoformat(),
        )
        session.add(row)
        record_audit(
            session,
            actor,
            action="comment.created",
            artefact_type="comment",
            artefact_id=row.id,
            engagement_id=payload.engagement_id,
            detail={
                "streamType": payload.stream_type,
                "targetId": payload.target_id,
                "targetLabel": payload.target_label,
            },
        )
        session.commit()
        session.refresh(row)
        return _to_model(row)


@router.post("/{comment_id}/resolve", response_model=CommentModel)
def resolve_comment(comment_id: str, actor: Actor = ActorDep) -> CommentModel:
    require_consultant(actor, "Only consultants may resolve comments")
    with get_session() as session:
        row = session.get(CommentRow, comment_id)
        if row is None or actor.id not in member_ids(
            _participants(session, row.engagement_id)
        ):
            raise HTTPException(status_code=404, detail="Comment not found")
        row.resolved = True
        session.add(row)
        record_audit(
            session,
            actor,
            action="comment.resolved",
            artefact_type="comment",
            artefact_id=comment_id,
            engagement_id=row.engagement_id,
            detail={"streamType": row.stream_type, "targetId": row.target_id},
        )
        session.commit()
        session.refresh(row)
        return _to_model(row)
