from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class InitializeResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    graph_uri: str = Field(alias="graphUri")
    initialized: bool
    triple_count: int = Field(alias="tripleCount")


class OwlClassModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    uri: str
    label: str
    function_unit: str | None = Field(default=None, alias="functionUnit")
    linked_bpmn_elements: list[str] = Field(
        default_factory=list, alias="linkedBpmnElements"
    )
    mapped_concepts: list[str] = Field(default_factory=list, alias="mappedConcepts")
    supports_goals: list[str] = Field(default_factory=list, alias="supportsGoals")
    equivalent_seeds: list[str] = Field(default_factory=list, alias="equivalentSeeds")
    # PB-127: WHICH of `mapped_concepts` are promoted. `equivalent_seeds` is a
    # property of the class, so a client that reads it per concept gets every
    # concept wrong but one. Always present, never null: a missing field means
    # "this server does not say", which the web side renders as its own state.
    promoted_concepts: list[str] = Field(default_factory=list, alias="promotedConcepts")
    # PB-126: which of `mapped_concepts` have a curated seed to promote to.
    # None means it could not be read; an empty list means none of them has one.
    promotable_concepts: list[str] | None = Field(
        default=None, alias="promotableConcepts"
    )
    # PB-156: False for a concept that came with the process, which stays.
    added_by_consultant: bool = Field(default=False, alias="addedByConsultant")


class OntologyEdgeModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    id: str
    source: str
    target: str
    label: str
    edge_type: str = Field(alias="edgeType")


class OntologyGraphResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    graph_uri: str = Field(alias="graphUri")
    classes: list[OwlClassModel]
    edges: list[OntologyEdgeModel]
    seed_classes: list[OwlClassModel] = Field(default_factory=list, alias="seedClasses")


class ShaclViolationModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    focus: str
    path: str
    message: str
    severity: str = "Violation"


class OntologyValidateResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    valid: bool
    violations: list[ShaclViolationModel]


class CreateClassRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    label: str
    function_unit: str | None = Field(default=None, alias="functionUnit")


class UpdateClassRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    uri: str
    label: str | None = None
    function_unit: str | None = Field(default=None, alias="functionUnit")


class RemoveClassRequest(BaseModel):
    uri: str


class LinkRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    class_uri: str = Field(alias="classUri")
    bpmn_element_id: str = Field(alias="bpmnElementId")


class UnlinkRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    class_uri: str = Field(alias="classUri")
    bpmn_element_id: str = Field(alias="bpmnElementId")


class BaselineCatalogResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    industries: dict[str, list[str]]
    thesauri: list[str]


class ThesaurusConceptModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    uri: str
    label: str
    notation: str | None = None
    definition: str | None = None
    broader_uri: str | None = Field(default=None, alias="broaderUri")


class ConceptMappingRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    class_uri: str = Field(alias="classUri")
    concept_uri: str = Field(alias="conceptUri")


class GoalLinkRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    class_uri: str = Field(alias="classUri")
    teleology_row_id: str = Field(alias="teleologyRowId")


class HealthResponse(BaseModel):
    """`status` is `ok` only when Postgres and Fuseki both passed.

    `postgres` is the check result. `ok` and `down` are measured. Any other
    value means the check did not return one of those, and `status` is
    `not_measured`. That is not a healthy database.
    """

    status: str
    fuseki: bool
    postgres: str


class AgentScheduleModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    id: str
    engagement_id: str = Field(alias="engagementId")
    stream_type: str = Field(alias="streamType")
    job_type: str = Field(alias="jobType")
    enabled: bool
    interval_hours: int = Field(alias="intervalHours")
    last_run_at: datetime | None = Field(default=None, alias="lastRunAt")
    next_due_at: datetime | None = Field(default=None, alias="nextDueAt")
    updated_at: datetime = Field(alias="updatedAt")


class AgentScheduleUpdateModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    stream_type: str = Field(alias="streamType")
    job_type: Literal["process-tags", "ontology-links"] = Field(alias="jobType")
    enabled: bool
    interval_hours: int = Field(alias="intervalHours", ge=1)


class AgentSchedulesPutRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    schedules: list[AgentScheduleUpdateModel]


class RunDueResultModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    id: str
    engagement_id: str = Field(alias="engagementId")
    stream_type: str = Field(alias="streamType")
    job_type: str = Field(alias="jobType")
    status: Literal["succeeded", "failed", "skipped"]
    detail: str | None = None


class RunDueResponseModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True, ser_json_by_alias=True)

    processed: int
    succeeded: int
    failed: int
    skipped: int
    results: list[RunDueResultModel]
