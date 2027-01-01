"""Step 7's handoff: a sign-off document pack and a spreadsheet of initiatives.

GET /api/v1/engagements/{id}/handoff.pdf    who approved what, the approved
                                            target state, the accepted initiatives
GET /api/v1/engagements/{id}/initiatives.csv   one line per accepted initiative

Both hold only what is agreed, and the pack says what it leaves out (PB-105).
"""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass
from datetime import datetime, timezone
from xml.sax.saxutils import escape

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table
from sqlmodel import Session, select

from audit import Actor, get_actor, record_audit
from db import get_session
from db_models import (
    AuditEventRow,
    EngagementRow,
    InitiativeRow,
    ProcessStateRow,
    TeleologyRowDB,
    ValueStreamRow,
)
from export_router import TABLE_STYLE, watermark_and_footer
from initiative_draft import _stream_label, _unit_label
from inventory_store import REMOVED, names
from membership import gate_engagement_access
from org_themes import ORG_THEMES
from stream_ids import STREAM_TYPES
from stream_scope import loaded_in_scope, stream_is_enabled

router = APIRouter(
    prefix="/api/v1/engagements",
    tags=["handoff"],
    dependencies=[Depends(gate_engagement_access)],
)

HORIZONS = ("now", "next", "later")
EFFECTS = ("replaces", "changes")  # of an initiative on an application
# As apps/web/lib/constants/org-themes.ts names them on screen.
THEME_LABELS = {
    "revenue": "Revenue",
    "cost": "Cost",
    "cx": "Customer experience",
    "ttm": "Time to market",
}

_styles = getSampleStyleSheet()
_body = _styles["BodyText"]
_cell = ParagraphStyle("handoffCell", parent=_body, fontSize=8, leading=10)
_head = ParagraphStyle(
    "handoffHead", parent=_cell, fontName="Helvetica-Bold", textColor=colors.white
)


@dataclass(frozen=True)
class Approval:
    by: str
    at: str


@dataclass(frozen=True)
class Handoff:
    """What is in scope of one engagement, read in one go."""

    engagement: EngagementRow
    streams: list[ValueStreamRow]
    process_changed: dict[str, str]
    rows: list[TeleologyRowDB]
    initiatives: list[InitiativeRow]
    approvals: dict[str, Approval]
    applications: dict[str, str]  # what each is called now, by its id

    def named(self, row: InitiativeRow, effect: str) -> list[str]:
        """What an initiative `replaces`, or `changes`, with its note."""
        return [
            self.applications.get(item["applicationId"], REMOVED)
            + (f" ({item['note']})" if item["note"] else "")
            for item in row.applications
            if item["effect"] == effect
        ]

    def stream(self, stream_type: str) -> str:
        config = self.engagement.value_streams_config or []
        labels = {item.get("type"): item.get("label") for item in config}
        return _stream_label(stream_type, labels)

    def function(self, unit: str) -> str:
        for item in self.engagement.enterprise_functions or []:
            if item.get("id") == unit and item.get("label"):
                return item["label"]
        return _unit_label(unit)

    def accepted(self) -> list[InitiativeRow]:
        return [row for row in self.initiatives if row.status == "accepted"]


def _approvals(session: Session, engagement_id: str) -> dict[str, Approval]:
    """The last approval of each process and target-state row, by its id."""
    events = session.exec(
        select(AuditEventRow)
        .where(
            AuditEventRow.engagement_id == engagement_id,
            AuditEventRow.action.in_(
                ["stream.approval_changed", "teleology.status_changed"]
            ),
        )
        .order_by(AuditEventRow.id)
    ).all()
    return {
        event.artefact_id: Approval(
            by=f"{event.actor_name} ({event.actor_role})", at=event.created_at
        )
        for event in events
        if (event.detail or {}).get("to") == "approved"
    }


def _read(engagement_id: str, file_name: str, actor: Actor) -> Handoff:
    """Read what the files hold, and record who took one."""
    with get_session() as session:
        engagement = session.get(EngagementRow, engagement_id)
        if not engagement:
            raise HTTPException(status_code=404, detail="Engagement not found")

        def rows_of(table) -> list:
            return list(
                session.exec(
                    select(table).where(table.engagement_id == engagement_id)
                ).all()
            )

        config = engagement.value_streams_config or []

        def place(stream_type: str) -> tuple[int, str]:
            known = stream_type in STREAM_TYPES
            return (STREAM_TYPES.index(stream_type) if known else 99, stream_type)

        handoff = Handoff(
            engagement=engagement,
            streams=sorted(
                loaded_in_scope(config, rows_of(ValueStreamRow)),
                key=lambda row: place(row.type),
            ),
            process_changed={
                row.stream_type: row.updated_at for row in rows_of(ProcessStateRow)
            },
            rows=sorted(
                (
                    row
                    for row in rows_of(TeleologyRowDB)
                    if stream_is_enabled(config, row.stream_type)
                ),
                key=lambda row: (place(row.stream_type), row.function_unit or ""),
            ),
            initiatives=sorted(
                (
                    row
                    for row in rows_of(InitiativeRow)
                    if any(stream_is_enabled(config, s) for s in row.streams or [])
                ),
                key=lambda row: (HORIZONS.index(row.horizon), row.created_at),
            ),
            approvals=_approvals(session, engagement_id),
            applications=names(session, engagement_id),
        )
        # The commit below expires what it still holds.
        session.expunge_all()
        record_audit(
            session,
            actor,
            action="engagement.exported",
            artefact_type="engagement",
            artefact_id=engagement_id,
            engagement_id=engagement_id,
            detail={"format": file_name},
        )
        session.commit()
        return handoff


def _text(text: str, style: ParagraphStyle = _cell) -> Paragraph:
    """Typed text, never markup: Paragraph would read `<b>` as bold."""
    return Paragraph(escape(text).replace("\n", "<br/>") or "—", style)


def _bullets(items: list[str]) -> str:
    return "\n".join(f"• {item}" for item in items)


def _table(head: list[str], rows: list[list[str]], widths: list[int]) -> Table:
    cells = [[_text(title, _head) for title in head]]
    cells += [[_text(value) for value in row] for row in rows]
    # Without splitInRow, one row longer than a page cannot be drawn at all.
    table = Table(
        cells, colWidths=[width * mm for width in widths], repeatRows=1, splitInRow=1
    )
    table.setStyle(TABLE_STYLE)
    return table


def _approved(approval: Approval | None, changed_at: str | None) -> str:
    if approval is None:
        return "Approved, by whom is not recorded"
    lines = [f"{approval.by}, {approval.at[:10]}"]
    if changed_at and changed_at > approval.at:
        lines.append(f"Edited after approval, {changed_at[:10]}")
    return "\n".join(lines)


def _objective(item: dict) -> str:
    measure = str(item.get("kpi") or "").strip()
    now, target = item.get("currentValue"), item.get("targetValue")
    values = " to ".join(str(value) for value in (now, target) if value)
    if values:
        measure = f"{measure}: {values}" if measure else values
    if item.get("horizon"):
        measure += f"{', ' if measure else ''}by {item['horizon']}"
    return f"{item['statement']} ({measure})" if measure else item["statement"]


def _themes(themes: dict) -> list[str]:
    """`{"cost": ["a"]}` on a goal row, `{"cost": "a"}` on an initiative."""
    lines = []
    for theme in ORG_THEMES:
        value = themes.get(theme)
        said = "; ".join(map(str, value)) if isinstance(value, list) else value
        if said:
            lines.append(f"{THEME_LABELS[theme]}: {said}")
    return lines


def _headed(parts: list[tuple[str, list[str]]]) -> str:
    return "\n".join(f"{name}\n{_bullets(items)}" for name, items in parts if items)


def _target_state(row: TeleologyRowDB) -> str:
    goals = [_objective(item) for item in row.objectives or []] or row.goals or []
    ambitions = [*(row.ambitions or []), *_themes(row.org_ambitions or {})]
    return _headed([("Goals", goals), ("Ambitions", ambitions)])


def _left_out(count: int, one: str, many: str) -> list[Paragraph]:
    if not count:
        return []
    return [_text(f"{count} {one if count == 1 else many}", _body)]


def _sign_off(handoff: Handoff) -> tuple[bool, str]:
    waiting = [
        f"{handoff.stream(row.type)} ({row.approval_status.replace('_', ' ')})"
        for row in handoff.streams
        if row.approval_status != "approved"
    ]
    if not handoff.streams:
        return False, "Not signed off. No process is in scope and loaded."
    if waiting:
        return False, f"Not signed off. Still to approve: {', '.join(waiting)}."
    return True, "Signed off. Every process in scope is approved."


def _story(handoff: Handoff) -> list:
    engagement = handoff.engagement
    heading = _styles["Heading2"]
    story: list = [
        _text(engagement.name, _styles["Title"]),
        _text(f"{engagement.client} · Sign-off and handoff", _styles["Heading3"]),
        _text(_sign_off(handoff)[1], _body),
        Spacer(1, 8),
        _text("Sign-off", heading),
    ]
    if handoff.streams:
        story.append(
            _table(
                ["Process", "Status", "Approved by"],
                [
                    [
                        handoff.stream(row.type),
                        row.approval_status.replace("_", " "),
                        _approved(
                            handoff.approvals.get(row.id),
                            handoff.process_changed.get(row.type),
                        )
                        if row.approval_status == "approved"
                        else "",
                    ]
                    for row in handoff.streams
                ],
                [60, 30, 90],
            )
        )

    story += [Spacer(1, 10), _text("Approved target state and gaps", heading)]
    approved = [row for row in handoff.rows if row.approval_status == "approved"]
    if approved:
        story.append(
            _table(
                ["Where", "Target state", "Gaps", "Approved by"],
                [
                    [
                        handoff.stream(row.stream_type)
                        + (
                            f"\n{handoff.function(row.function_unit)}"
                            if row.function_unit
                            else ""
                        ),
                        _target_state(row),
                        _bullets(row.gaps or []),
                        _approved(handoff.approvals.get(row.id), row.updated_at),
                    ]
                    for row in approved
                ],
                [30, 70, 50, 30],
            )
        )
    else:
        story.append(_text("No target-state row is approved.", _body))
    story += _left_out(
        sum(
            1
            for row in handoff.rows
            if row.approval_status != "approved" and (_target_state(row) or row.gaps)
        ),
        "target-state row with content is not approved and is left out.",
        "target-state rows with content are not approved and are left out.",
    )

    story += [Spacer(1, 10), _text("Initiative portfolio", heading)]
    accepted = handoff.accepted()
    if accepted:
        story.append(
            _table(
                [
                    "Initiative",
                    "When",
                    "Processes and functions",
                    "Applications",
                    "What it brings",
                ],
                [
                    [
                        "\n".join(filter(None, [row.name, row.narrative])),
                        row.horizon.title(),
                        "\n".join(
                            [
                                *(handoff.stream(s) for s in row.streams or []),
                                *(
                                    handoff.function(u)
                                    for u in row.function_units or []
                                ),
                            ]
                        ),
                        _headed(
                            [
                                (effect.title(), handoff.named(row, effect))
                                for effect in EFFECTS
                            ]
                        ),
                        _bullets(_themes(row.org_impact or {})),
                    ]
                    for row in accepted
                ],
                [55, 15, 35, 40, 35],
            )
        )
    else:
        story.append(_text("No initiative is accepted.", _body))
    story += _left_out(
        sum(1 for row in handoff.initiatives if row.status == "draft"),
        "draft initiative is not accepted and is left out.",
        "draft initiatives are not accepted and are left out.",
    )
    return story


def _file(content: bytes, media_type: str, name: str) -> Response:
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )


@router.get("/{engagement_id}/handoff.pdf")
def handoff_pack(engagement_id: str, actor: Actor = Depends(get_actor)) -> Response:
    handoff = _read(engagement_id, "handoff.pdf", actor)
    signed_off, _ = _sign_off(handoff)
    buffer = io.BytesIO()
    page = watermark_and_footer(
        "CONFIDENTIAL" if signed_off else "DRAFT - NOT SIGNED OFF",
        datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
    )
    SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title=f"Sign-off and handoff — {handoff.engagement.name}",
        author="OTS",
    ).build(_story(handoff), onFirstPage=page, onLaterPages=page)
    return _file(buffer.getvalue(), "application/pdf", f"handoff-{engagement_id}.pdf")


def _safe_cell(value: str) -> str:
    """A spreadsheet runs a cell that starts like this as a formula."""
    return f"'{value}" if value.startswith(("=", "+", "-", "@", "\t", "\r")) else value


def _origin(row: InitiativeRow) -> str:
    """The words on the initiative card (`initiative-card.tsx`)."""
    if row.source == "manual":
        return "Written by hand"
    drafted = "From alignment scores" if row.source == "heuristic" else "AI draft"
    return f"{drafted}, edited" if row.edited_by_person else drafted


@router.get("/{engagement_id}/initiatives.csv")
def initiative_sheet(engagement_id: str, actor: Actor = Depends(get_actor)) -> Response:
    handoff = _read(engagement_id, "initiatives.csv", actor)
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        [
            "ID",
            "Initiative",
            "Summary",
            "Horizon",
            "Processes",
            "Functions",
            "Combines options",
            *(effect.title() for effect in EFFECTS),
            *(THEME_LABELS[theme] for theme in ORG_THEMES),
            "Origin",
        ]
    )
    for row in handoff.accepted():
        impact = row.org_impact or {}
        cells = [
            row.id,
            row.name,
            row.narrative or "",
            row.horizon.title(),
            "; ".join(handoff.stream(s) for s in row.streams or []),
            "; ".join(handoff.function(u) for u in row.function_units or []),
            "; ".join(row.consolidates or []),
            *("; ".join(handoff.named(row, effect)) for effect in EFFECTS),
            *(str(impact.get(theme) or "") for theme in ORG_THEMES),
            _origin(row),
        ]
        writer.writerow([_safe_cell(cell) for cell in cells])
    # The byte-order mark is how Excel knows the file is UTF-8.
    content = buffer.getvalue().encode("utf-8-sig")
    return _file(content, "text/csv", f"initiatives-{engagement_id}.csv")
