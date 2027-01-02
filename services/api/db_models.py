from __future__ import annotations

from datetime import date, datetime, timezone
from typing import ClassVar

import sqlalchemy as sa
from sqlalchemy import Column, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import Field, SQLModel


class EngagementRow(SQLModel, table=True):
    __tablename__ = "engagements"

    id: str = Field(primary_key=True)
    name: str
    client: str
    description: str | None = None
    industry: str = "generic"
    status: str = "draft"
    participants: list = Field(default_factory=list, sa_column=Column(JSONB))
    # Per-engagement configuration, seeded from the industry profile at create
    # time (see services/api/profiles.py). function_units = ordered list of
    # active function ids; enterprise_functions = [{id, label, standardId,
    # isCustom, token}] client directory; value_streams_config = [{type, label,
    # enabled, origin, sourceIndustry}]. Empty on legacy rows — API falls back.
    function_units: list = Field(default_factory=list, sa_column=Column(JSONB))
    enterprise_functions: list = Field(default_factory=list, sa_column=Column(JSONB))
    value_streams_config: list = Field(default_factory=list, sa_column=Column(JSONB))
    created_at: str
    updated_at: str


class PersonRow(SQLModel, table=True):
    """Someone who has signed in, so a consultant can pick them (PB-139)."""

    __tablename__ = "people"

    id: str = Field(primary_key=True)  # Actor.id: the token's `sub` under SSO
    name: str
    username: str | None = None
    role: str  # the sign-in role, not a role on any engagement
    verified: bool = False  # a token proved it; demo headers did not
    last_seen_at: str  # UTC, `now_iso()`; the picker hides old ones (PB-160)


class ValueStreamRow(SQLModel, table=True):
    __tablename__ = "value_streams"

    id: str = Field(primary_key=True)
    engagement_id: str = Field(foreign_key="engagements.id", index=True)
    type: str
    baseline_id: str
    baseline_loaded: bool = False
    approval_status: str = "draft"


class AgentScheduleRow(SQLModel, table=True):
    __tablename__ = "agent_schedules"
    __table_args__ = (
        sa.UniqueConstraint(
            "engagement_id",
            "stream_type",
            "job_type",
            name="uq_agent_schedules_engagement_stream_job",
        ),
    )

    id: str = Field(primary_key=True)
    # The cascade the `e1a2b3c4d5f6` migration declares, declared here too, so
    # a `create_all` database gets the same constraint as a migrated one.
    # `delete_engagement` removes these rows itself; this is the backstop.
    engagement_id: str = Field(
        sa_column=Column(
            sa.String,
            sa.ForeignKey("engagements.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        )
    )
    stream_type: str
    job_type: str
    enabled: bool = False
    interval_hours: int = 24
    last_run_at: datetime | None = Field(
        default=None,
        sa_column=Column(sa.DateTime(timezone=True), nullable=True),
    )
    next_due_at: datetime | None = Field(
        default=None,
        sa_column=Column(sa.DateTime(timezone=True), nullable=True),
    )
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )


class ProcessStateRow(SQLModel, table=True):
    __tablename__ = "process_states"

    engagement_id: str = Field(primary_key=True, foreign_key="engagements.id")
    stream_type: str = Field(primary_key=True)
    bpmn_xml: str = Field(sa_column=Column(Text))
    element_meta: dict = Field(default_factory=dict, sa_column=Column(JSONB))
    updated_at: str


class InventoryEntry(SQLModel):
    """What is known about something the client runs. None is "not known"."""

    noun: ClassVar[str]
    id_prefix: ClassVar[str]

    # The engagement is in the key, so another engagement's id finds nothing.
    engagement_id: str = Field(
        primary_key=True, foreign_key="engagements.id", ondelete="CASCADE"
    )
    id: str = Field(primary_key=True)
    name: str
    owner_function: str | None = None  # an id in the engagement's directory
    owner_contact: str | None = None
    origin: str | None = None  # bought | built
    in_use_since: date | None = None
    in_use_since_approximate: bool = False
    created_at: str
    updated_at: str


class ApplicationRow(InventoryEntry, table=True):
    """One of a client's applications (PB-108). A step's `systems` name its id."""

    noun = "application"
    id_prefix = "app"
    __tablename__ = "applications"
    __table_args__ = (
        sa.Index(
            "uq_applications_name", "engagement_id", sa.text("lower(name)"), unique=True
        ),
    )

    # Ids of platforms, sorted. Empty is "not known", as for the other facts.
    platform_ids: list = Field(
        default_factory=list,
        sa_column=Column(JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")),
    )


class PlatformRow(InventoryEntry, table=True):
    """Something that a client's applications run on (PB-108)."""

    noun = "platform"
    id_prefix = "plat"
    __tablename__ = "platforms"
    __table_args__ = (
        sa.Index(
            "uq_platforms_name", "engagement_id", sa.text("lower(name)"), unique=True
        ),
    )


class ClientPurposeRow(SQLModel, table=True):
    """What the client is for (PB-109). No row means nobody has written it."""

    __tablename__ = "client_purposes"

    engagement_id: str = Field(
        primary_key=True, foreign_key="engagements.id", ondelete="CASCADE"
    )
    statement: str
    # Business value -> sentences. A value that is not in it was not named.
    ambitions: dict = Field(sa_column=Column(JSONB, nullable=False))
    updated_by_id: str
    updated_by_name: str
    updated_at: str


class CommentRow(SQLModel, table=True):
    __tablename__ = "process_comments"

    id: str = Field(primary_key=True)
    engagement_id: str = Field(foreign_key="engagements.id", index=True)
    stream_type: str
    author_id: str
    author_name: str
    role: str
    target_type: str = "bpmn_element"
    target_id: str
    target_label: str
    function_unit: str | None = None
    body: str = Field(sa_column=Column(Text))
    resolved: bool = False
    created_at: str


class ConnectorConnectionRow(SQLModel, table=True):
    __tablename__ = "connector_connections"

    engagement_id: str = Field(primary_key=True, foreign_key="engagements.id")
    connector_type: str = Field(primary_key=True)  # salesforce | jira
    connected: bool = False
    instance_url: str = ""
    last_sync_at: str | None = None
    last_preview_at: str | None = None
    last_applied_at: str | None = None


class ConnectorMappingRow(SQLModel, table=True):
    __tablename__ = "connector_field_mappings"

    id: str = Field(primary_key=True)
    engagement_id: str = Field(foreign_key="engagements.id", index=True)
    connector_type: str
    source_field: str
    target_field: str
    target_type: str  # bpmn_task | owl_class | process_meta
    target_label: str
    stream_type: str


class AuditEventRow(SQLModel, table=True):
    """Append-only audit trail: who did what to which artefact, when."""

    __tablename__ = "audit_events"

    id: int | None = Field(default=None, primary_key=True)
    actor_id: str
    actor_name: str
    actor_role: str = "consultant"
    action: str  # e.g. "engagement.created", "process.element_tagged"
    artefact_type: str  # engagement | value_stream | process_state | ...
    artefact_id: str
    engagement_id: str | None = Field(default=None, index=True)
    detail: dict = Field(default_factory=dict, sa_column=Column(JSONB))
    created_at: str


class SolutionOptionRow(SQLModel, table=True):
    """AI-drafted, stream-scoped option that closes a gap between the current
    process/ontology state and the teleology. Lifecycle: draft → accepted /
    dismissed; accepting never auto-mutates approved artefacts."""

    __tablename__ = "solution_options"

    id: str = Field(primary_key=True)
    engagement_id: str = Field(foreign_key="engagements.id", index=True)
    stream_type: str
    function_unit: str | None = None
    teleology_row_id: str | None = None
    title: str
    option_type: str = "strategic"  # quick_win | strategic | transformational
    rationale: str = Field(sa_column=Column(Text))
    proposed_changes: list = Field(default_factory=list, sa_column=Column(JSONB))
    impacted_steps: list = Field(default_factory=list, sa_column=Column(JSONB))
    impacted_classes: list = Field(default_factory=list, sa_column=Column(JSONB))
    effort: str = "medium"  # low | medium | high
    impact: str = "medium"  # low | medium | high
    status: str = "draft"  # draft | accepted | dismissed
    source: str = "claude"
    created_at: str
    updated_at: str


class InitiativeRow(SQLModel, table=True):
    """Cross-stream transformation initiative candidate: the bigger-picture
    object that links gaps/options across several value streams."""

    __tablename__ = "initiatives"

    id: str = Field(primary_key=True)
    engagement_id: str = Field(foreign_key="engagements.id", index=True)
    name: str
    narrative: str = Field(sa_column=Column(Text))
    streams: list = Field(default_factory=list, sa_column=Column(JSONB))
    function_units: list = Field(default_factory=list, sa_column=Column(JSONB))
    stream_links: list = Field(default_factory=list, sa_column=Column(JSONB))
    consolidates: list = Field(default_factory=list, sa_column=Column(JSONB))
    org_impact: dict = Field(default_factory=dict, sa_column=Column(JSONB))
    # PB-108: [{applicationId, effect: replaces | changes, note}], by people only.
    applications: list = Field(
        default_factory=list,
        sa_column=Column(JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")),
    )
    horizon: str = "next"  # now | next | later
    status: str = "draft"  # draft | accepted | dismissed
    source: str = "claude"
    # PB-110: a person wrote or changed the content, so a new AI draft must keep
    # it. Not readable from `source` (where the row came from) or `updated_at`
    # (a status change moves it too).
    edited_by_person: bool = Field(
        default=False, sa_column_kwargs={"server_default": "false"}
    )
    created_at: str
    updated_at: str


class TeleologyRowDB(SQLModel, table=True):
    __tablename__ = "teleology_rows"

    id: str = Field(primary_key=True)
    engagement_id: str = Field(foreign_key="engagements.id", index=True)
    stream_type: str
    function_unit: str | None = None
    goals: list = Field(default_factory=list, sa_column=Column(JSONB))
    gaps: list = Field(default_factory=list, sa_column=Column(JSONB))
    ambitions: list = Field(default_factory=list, sa_column=Column(JSONB))
    org_ambitions: dict = Field(default_factory=dict, sa_column=Column(JSONB))
    objectives: list = Field(default_factory=list, sa_column=Column(JSONB))
    approval_status: str = "draft"
    updated_at: str


# --- Actor–Method process model (see docs/superpowers/specs/
# 2026-07-13-actor-method-process-model-design.md) ---


class ActorRow(SQLModel, table=True):
    """An actor that owns methods. engagement_id NULL = shared catalog actor.
    function_unit is required — every actor is tagged to one of the 11 units."""

    __tablename__ = "actors"

    id: str = Field(primary_key=True)
    engagement_id: str | None = Field(
        default=None, foreign_key="engagements.id", index=True
    )
    name: str
    kind: str = "role"  # role | system | person | organization
    function_unit: str  # one of the 11 function units (required tag)
    description: str | None = None
    created_at: str


class MethodRow(SQLModel, table=True):
    """A function/method owned by an actor. Its parameters live in method_params."""

    __tablename__ = "methods"

    id: str = Field(primary_key=True)
    actor_id: str = Field(foreign_key="actors.id", index=True)
    engagement_id: str | None = Field(
        default=None, foreign_key="engagements.id", index=True
    )
    name: str
    description: str | None = None
    created_at: str


class MethodParamRow(SQLModel, table=True):
    """A typed input/output parameter of a method. concept_uri = ontology type."""

    __tablename__ = "method_params"

    id: str = Field(primary_key=True)
    method_id: str = Field(foreign_key="methods.id", index=True)
    direction: str  # input | output
    name: str  # variable name
    concept_uri: str  # ontology class / thesaurus concept = the type
    concept_label: str | None = None
    required: bool = True
    seq: int = 0


class ProcessStepRow(SQLModel, table=True):
    """One ordered method invocation in a process (engagement + stream).

    input_bindings maps each input param name → the process variable feeding it.
    output_bindings maps each output param name → the variable it produces
    (defaults to the param name)."""

    __tablename__ = "process_steps"

    id: str = Field(primary_key=True)
    engagement_id: str = Field(foreign_key="engagements.id", index=True)
    stream_type: str = Field(index=True)
    method_id: str = Field(foreign_key="methods.id")
    seq: int = 0
    input_bindings: dict = Field(default_factory=dict, sa_column=Column(JSONB))
    output_bindings: dict = Field(default_factory=dict, sa_column=Column(JSONB))
    label: str | None = None


class ProcessGlobalRow(SQLModel, table=True):
    """An initialised typed variable in a process's variable space."""

    __tablename__ = "process_globals"

    id: str = Field(primary_key=True)
    engagement_id: str = Field(foreign_key="engagements.id", index=True)
    stream_type: str = Field(index=True)
    name: str
    concept_uri: str
    concept_label: str | None = None
    initial_value: str | None = None


# ── Template component model (S1) ────────────────────────────────────────────
# Design: .agent-rfc/designs/template-component-model-s1.md. Rows mirror
# services/templates/model.py; services/api/template_store.py is the only
# writer and validates every pack before writing. Patterns are stored as OTTR
# pattern IRIs from services/templates/patterns/ots.stottr — kind is derived
# from that catalog, never stored.


class TemplatePackRow(SQLModel, table=True):
    __tablename__ = "template_packs"

    id: str = Field(primary_key=True)
    name: str
    layer: str
    version: int = 1
    status: str = "draft"
    source: str | None = None
    source_version: str | None = None
    licence: str | None = None
    # Recorded licence check. Null is not verified. The licence text is not this.
    licence_verified_at: str | None = None
    # Copied from the mapping file's agent-draft marker at import. Default
    # false does not mean the mapping was reviewed.
    mapping_draft: bool = False
    attribution: str | None = Field(default=None, sa_column=Column(Text))
    # sha256 of the pack's canonical content JSON (version excluded): a replay
    # of an identical save is a no-op instead of a stale-version error.
    content_hash: str
    created_at: str
    updated_at: str


class TemplatePackDependencyRow(SQLModel, table=True):
    __tablename__ = "template_pack_dependencies"

    pack_id: str = Field(
        sa_column=Column(
            sa.String,
            sa.ForeignKey("template_packs.id", ondelete="CASCADE"),
            primary_key=True,
        )
    )
    depends_on: str = Field(
        sa_column=Column(
            sa.String, sa.ForeignKey("template_packs.id"), primary_key=True
        )
    )


class TemplateComponentRow(SQLModel, table=True):
    __tablename__ = "template_components"
    __table_args__ = (
        sa.UniqueConstraint("pack_id", "key", name="uq_template_components_pack_key"),
    )

    id: str = Field(primary_key=True)
    pack_id: str = Field(
        sa_column=Column(
            sa.String,
            sa.ForeignKey("template_packs.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        )
    )
    pattern: str
    key: str
    label: str
    definition: str | None = Field(default=None, sa_column=Column(Text))
    args: dict = Field(default_factory=dict, sa_column=Column(JSONB))
    source_ref: str | None = None


class TemplateAttributeRow(SQLModel, table=True):
    __tablename__ = "template_attributes"
    __table_args__ = (
        sa.UniqueConstraint(
            "component_id", "key", name="uq_template_attributes_component_key"
        ),
    )

    id: str = Field(primary_key=True)
    pack_id: str = Field(
        sa_column=Column(
            sa.String,
            sa.ForeignKey("template_packs.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        )
    )
    component_id: str = Field(
        sa_column=Column(
            sa.String,
            sa.ForeignKey("template_components.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        )
    )
    key: str
    label: str
    datatype: str
    definition: str | None = Field(default=None, sa_column=Column(Text))
    unit: str | None = None
    is_key: bool = False
    min_cardinality: int | None = None
    max_cardinality: int | None = None


class TemplateEdgeRow(SQLModel, table=True):
    """Edge endpoints may live in a dependency pack, so from_id / to_id carry no
    FK; template_store validates them (and every dependent pack) on each save."""

    __tablename__ = "template_edges"

    id: str = Field(primary_key=True)
    pack_id: str = Field(
        sa_column=Column(
            sa.String,
            sa.ForeignKey("template_packs.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        )
    )
    pattern: str
    from_id: str = Field(index=True)
    to_id: str = Field(index=True)
    label: str | None = None
    args: dict = Field(default_factory=dict, sa_column=Column(JSONB))
    source_ref: str | None = None


class TemplateAxiomRow(SQLModel, table=True):
    __tablename__ = "template_axioms"

    id: str = Field(primary_key=True)
    pack_id: str = Field(
        sa_column=Column(
            sa.String,
            sa.ForeignKey("template_packs.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        )
    )
    anchor_id: str | None = Field(default=None, index=True)
    form: str  # ottr | turtle
    pattern: str | None = None
    args: dict = Field(default_factory=dict, sa_column=Column(JSONB))
    turtle: str | None = Field(default=None, sa_column=Column(Text))
    plain_language: str | None = Field(default=None, sa_column=Column(Text))
    status: str = "active"
    source_ref: str | None = None


class TemplateAxiomRefRow(SQLModel, table=True):
    """Every element an axiom mentions (component, attribute or edge id).
    Derived by services.templates.axioms.axiom_refs — never written by hand."""

    __tablename__ = "template_axiom_refs"

    axiom_id: str = Field(
        sa_column=Column(
            sa.String,
            sa.ForeignKey("template_axioms.id", ondelete="CASCADE"),
            primary_key=True,
        )
    )
    ref_id: str = Field(primary_key=True, index=True)


# ── Template packs cloned into engagements (PB-140) ──────────────────────────
# Design: .agent-rfc/designs/pb-140-clone-pack.md. engagement_pack_store is the
# only writer. pack_id and derived_from carry no FK: a pack that is saved again
# deletes and re-inserts its rows, and a clone outlives that.


class EngagementPackRow(SQLModel, table=True):
    """One template pack as it was when it was copied into an engagement."""

    __tablename__ = "engagement_packs"

    id: str = Field(primary_key=True)  # <engagement id>.<pack id>: one copy each
    engagement_id: str = Field(
        sa_column=Column(
            sa.String,
            sa.ForeignKey("engagements.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        )
    )
    pack_id: str
    pack_version: int
    name: str
    layer: str
    source: str | None = None
    source_version: str | None = None
    licence: str | None = None
    licence_verified_at: str | None = None
    attribution: str | None = Field(default=None, sa_column=Column(Text))
    dependencies: list = Field(  # template pack ids
        default_factory=list, sa_column=Column(JSONB, nullable=False)
    )
    cloned_by: str
    cloned_by_name: str
    cloned_at: str


def _engagement_pack_fk() -> Column:
    return Column(
        sa.String,
        sa.ForeignKey("engagement_packs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )


class EngagementComponentRow(SQLModel, table=True):
    __tablename__ = "engagement_components"

    id: str = Field(primary_key=True)
    engagement_pack_id: str = Field(sa_column=_engagement_pack_fk())
    derived_from: str
    pattern: str
    key: str
    label: str
    definition: str | None = Field(default=None, sa_column=Column(Text))
    args: dict = Field(default_factory=dict, sa_column=Column(JSONB, nullable=False))
    source_ref: str | None = None


class EngagementAttributeRow(SQLModel, table=True):
    __tablename__ = "engagement_attributes"

    id: str = Field(primary_key=True)
    engagement_pack_id: str = Field(sa_column=_engagement_pack_fk())
    derived_from: str
    component_id: str
    key: str
    label: str
    datatype: str
    definition: str | None = Field(default=None, sa_column=Column(Text))
    unit: str | None = None
    is_key: bool = False
    min_cardinality: int | None = None
    max_cardinality: int | None = None


class EngagementEdgeRow(SQLModel, table=True):
    """An end may be in another pack cloned into the same engagement."""

    __tablename__ = "engagement_edges"

    id: str = Field(primary_key=True)
    engagement_pack_id: str = Field(sa_column=_engagement_pack_fk())
    derived_from: str
    pattern: str
    from_id: str
    to_id: str
    label: str | None = None
    args: dict = Field(default_factory=dict, sa_column=Column(JSONB, nullable=False))
    source_ref: str | None = None


class EngagementAxiomRow(SQLModel, table=True):
    __tablename__ = "engagement_axioms"

    id: str = Field(primary_key=True)
    engagement_pack_id: str = Field(sa_column=_engagement_pack_fk())
    derived_from: str
    anchor_id: str | None = None
    form: str
    pattern: str | None = None
    args: dict = Field(default_factory=dict, sa_column=Column(JSONB, nullable=False))
    turtle: str | None = Field(default=None, sa_column=Column(Text))
    plain_language: str | None = Field(default=None, sa_column=Column(Text))
    status: str
    source_ref: str | None = None


class EvidenceSnapshotRow(SQLModel, table=True):
    """One extract from one source, with the provenance that makes it evidence.

    Immutable: a re-upload is a new snapshot, so provenance is never rewritten.
    See `.agent-rfc/designs/pb-083-evidence-architecture.md`.
    """

    __tablename__ = "evidence_snapshots"

    id: str = Field(primary_key=True)
    engagement_id: str = Field(
        sa_column=Column(
            sa.String,
            sa.ForeignKey("engagements.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        )
    )
    #: None for evidence that is not stream-scoped: a data dictionary and a
    #: record sample describe the client's systems, not one value stream.
    stream_type: str | None = None
    contract_version: str
    #: "declared_by_uploader" where a claim was made; None where none was.
    #: Never a verified value — nothing here inspects a sample.
    redaction: str | None = None
    source_kind: str
    source_system: str
    source_name: str
    extract_id: str
    extracted_at: str
    extracted_by: str
    summary: dict = Field(default_factory=dict, sa_column=Column(JSONB))
    created_at: str


class EvidenceEventRow(SQLModel, table=True):
    """One event-log row of a snapshot. `case_key` is opaque by the time it
    reaches here: the source's own case identifier is dropped at the adapter."""

    __tablename__ = "evidence_events"

    id: int | None = Field(default=None, primary_key=True)
    snapshot_id: str = Field(
        sa_column=Column(
            sa.String,
            sa.ForeignKey("evidence_snapshots.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        )
    )
    case_key: str
    activity: str
    occurred_at: str
    ordinal: int


class EvidenceMetricRow(SQLModel, table=True):
    """One measured number of a snapshot."""

    __tablename__ = "evidence_metrics"

    id: int | None = Field(default=None, primary_key=True)
    snapshot_id: str = Field(
        sa_column=Column(
            sa.String,
            sa.ForeignKey("evidence_snapshots.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        )
    )
    name: str
    value: float
    unit: str | None = None
    period_start: str | None = None
    period_end: str | None = None


class EvidenceSchemaFieldRow(SQLModel, table=True):
    """One field of one object, as the client's data dictionary reports it."""

    __tablename__ = "evidence_schema_fields"

    id: int | None = Field(default=None, primary_key=True)
    snapshot_id: str = Field(
        sa_column=Column(
            sa.String,
            sa.ForeignKey("evidence_snapshots.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        )
    )
    object_name: str
    field_name: str
    data_type: str | None = None
    nullable: bool | None = None
    relates_to: str | None = None
    #: One observed value, where an adapter saw one. None is "none observed",
    #: not "the field is empty".
    example_value: str | None = None


class EvidenceSampleRow(SQLModel, table=True):
    """One sample record, redacted by its uploader and not by this code."""

    __tablename__ = "evidence_samples"

    id: int | None = Field(default=None, primary_key=True)
    snapshot_id: str = Field(
        sa_column=Column(
            sa.String,
            sa.ForeignKey("evidence_snapshots.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        )
    )
    object_name: str
    ordinal: int
    values: dict = Field(default_factory=dict, sa_column=Column(JSONB))
