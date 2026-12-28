from __future__ import annotations

import asyncio
import uuid
from dataclasses import dataclass

from audit import Actor, ActorDep
from db import get_session
from db_models import EngagementRow, ProcessStateRow
from fastapi import APIRouter, Depends, HTTPException, Query

from membership import gate_engagement_access
from fastapi.responses import Response
from fuseki_client import DEFAULT_INDUSTRY, FusekiClient, FusekiError
from bpmn_utils import extract_tasks
from process_targets import bpmn_step_status
from models import (
    BaselineCatalogResponse,
    ConceptMappingRequest,
    CreateClassRequest,
    GoalLinkRequest,
    InitializeResponse,
    LinkRequest,
    OntologyEdgeModel,
    OntologyGraphResponse,
    OntologyValidateResponse,
    OwlClassModel,
    ShaclViolationModel,
    ThesaurusConceptModel,
    UnlinkRequest,
    UpdateClassRequest,
)
from rdflib import Graph
from scope import ConsultantDep, require_consultant, require_edit_element
from solutions_router import usable_streams
from stream_ids import (
    STREAM_LABELS,
    is_custom_stream_type,
    validate_stream_or_custom,
)
from teleology_router import allowed_function_units

from services.ingest.shacl_validate import (
    ShaclViolation,
    build_class_candidate_graph,
    load_shapes,
    validate_graph_shacl,
)

router = APIRouter(
    prefix="/api/v1/ontology",
    tags=["ontology"],
    dependencies=[Depends(gate_engagement_access)],
)
fuseki = FusekiClient()


@router.get("/baselines", response_model=BaselineCatalogResponse)
async def list_baselines() -> BaselineCatalogResponse:
    return BaselineCatalogResponse(
        industries=fuseki.list_baselines(),
        thesauri=fuseki.list_thesauri(),
    )


@router.get("/baselines/{industry}/{stream_type}/bpmn")
async def get_baseline_bpmn(industry: str, stream_type: str) -> Response:
    """Serve the generated BPMN 2.0 XML for an industry baseline."""
    _validate_stream(stream_type)
    bpmn_path = fuseki.baseline_path(stream_type, industry).with_suffix(".bpmn")
    if not bpmn_path.exists():
        raise HTTPException(
            status_code=404, detail=f"Baseline BPMN not found: {bpmn_path.name}"
        )
    return Response(
        content=bpmn_path.read_text(encoding="utf-8"), media_type="application/xml"
    )


@router.get("/thesaurus/{framework}/search", response_model=list[ThesaurusConceptModel])
async def search_thesaurus(
    framework: str,
    q: str = Query(min_length=2),
    limit: int = Query(default=25, le=100),
) -> list[ThesaurusConceptModel]:
    try:
        await fuseki.ensure_dataset()
        concepts = await fuseki.search_thesaurus(framework, q, limit)
        return [ThesaurusConceptModel(**item) for item in concepts]
    except FusekiError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error


@router.post(
    "/{engagement_id}/{stream_type}/initialize", response_model=InitializeResponse
)
async def initialize_graph(
    engagement_id: str,
    stream_type: str,
    force: bool = Query(default=False),
    industry: str = Query(default=DEFAULT_INDUSTRY),
    actor: Actor = ActorDep,
) -> InitializeResponse:
    _validate_stream(stream_type)
    graph_uri = fuseki.graph_uri(engagement_id, stream_type)
    # PB-132: reads the engagement row, so it runs in a thread.
    origin, resolved_industry = await asyncio.to_thread(
        _stream_origin_and_industry, engagement_id, stream_type, industry
    )

    try:
        await fuseki.ensure_dataset()
        count = await fuseki.graph_triple_count(graph_uri)
        initialized = False

        if force:
            require_consultant(
                actor, "Only consultants may force-reload ontology baselines"
            )
            if origin == "custom":
                await fuseki.seed_blank_ontology(graph_uri, stream_type)
            else:
                await fuseki.reload_baseline(graph_uri, stream_type, resolved_industry)
            initialized = True
            count = await fuseki.graph_triple_count(graph_uri)
        elif count == 0:
            require_consultant(
                actor, "Only consultants may initialize ontology baselines"
            )
            if origin == "custom":
                await fuseki.seed_blank_ontology(graph_uri, stream_type)
            else:
                await fuseki.load_baseline(graph_uri, stream_type, resolved_industry)
            initialized = True
            count = await fuseki.graph_triple_count(graph_uri)

        return InitializeResponse(
            graph_uri=graph_uri,
            initialized=initialized,
            triple_count=count,
        )
    except FusekiError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error


async def _fill_if_empty(
    graph_uri: str, stream_type: str, origin: str | None, industry: str
) -> None:
    """Give a process nobody has opened yet the concepts it starts with."""
    if await fuseki.graph_triple_count(graph_uri):
        return
    if origin == "custom" or is_custom_stream_type(stream_type):
        await fuseki.seed_blank_ontology(graph_uri, stream_type)
    else:
        await fuseki.load_baseline(graph_uri, stream_type, industry)


async def _load_ontology_payload(
    graph_uri: str,
    stream_type: str,
    *,
    engagement_id: str | None = None,
    industry: str = DEFAULT_INDUSTRY,
) -> dict[str, object]:
    origin = None
    resolved_industry = industry
    if engagement_id:
        # PB-132: reads the engagement row, so it runs in a thread.
        origin, resolved_industry = await asyncio.to_thread(
            _stream_origin_and_industry, engagement_id, stream_type, industry
        )

    await _fill_if_empty(graph_uri, stream_type, origin, resolved_industry)

    payload = await fuseki.fetch_ontology(graph_uri)
    if (
        origin != "custom"
        and not is_custom_stream_type(stream_type)
        and len(payload["edges"]) == 0
        and len(payload["classes"]) > 0
    ):
        await fuseki.reload_baseline(graph_uri, stream_type, resolved_industry)
        payload = await fuseki.fetch_ontology(graph_uri)

    return payload


@router.get("/{engagement_id}/{stream_type}", response_model=OntologyGraphResponse)
async def get_graph(
    engagement_id: str, stream_type: str, actor: Actor = ActorDep
) -> OntologyGraphResponse:
    _validate_stream(stream_type)
    graph_uri = fuseki.graph_uri(engagement_id, stream_type)

    try:
        await fuseki.ensure_dataset()
        payload = await _load_ontology_payload(
            graph_uri, stream_type, engagement_id=engagement_id
        )
        classes = await fuseki.enrich_equivalent_seeds(
            engagement_id, list(payload["classes"])
        )
        seed_classes: list[dict] = []
        try:
            seed_classes = await fuseki.fetch_graph(
                fuseki.seeds_graph_uri(engagement_id)
            )
        except FusekiError:
            seed_classes = []
        return OntologyGraphResponse(
            graphUri=graph_uri,
            classes=[OwlClassModel(**item) for item in classes],
            edges=[OntologyEdgeModel(**item) for item in payload["edges"]],
            seedClasses=[OwlClassModel(**item) for item in seed_classes],
        )
    except FusekiError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error


async def _require_class_scope(actor: Actor, graph_uri: str, class_uri: str) -> dict:
    match = await fuseki.fetch_class(graph_uri, class_uri)
    if not match:
        raise HTTPException(status_code=404, detail="Class not found")
    require_edit_element(actor, match.get("functionUnit"))
    return match


def _serialize_violations(
    violations: list[ShaclViolation],
) -> list[dict[str, str]]:
    return [
        ShaclViolationModel(
            focus=item.focus,
            path=item.path,
            message=item.message,
            severity=item.severity,
        ).model_dump(by_alias=True)
        for item in violations
    ]


def _class_validation_graph(classes: list[dict[str, object]]) -> Graph:
    graph = Graph()
    for item in classes:
        candidate = build_class_candidate_graph(
            uri=str(item["uri"]),
            label=item.get("label") if isinstance(item.get("label"), str) else None,
            function_unit=(
                item.get("functionUnit")
                if isinstance(item.get("functionUnit"), str)
                else None
            ),
        )
        for triple in candidate:
            graph.add(triple)
    return graph


@dataclass(frozen=True)
class _EngagementRules:
    """What a concept is checked against."""

    function_units: set[str]
    # Label of every process whose names count, this one included.
    process_labels: dict[str, str]


def _engagement_rules(engagement_id: str, stream_type: str) -> _EngagementRules:
    with get_session() as session:
        engagement = session.get(EngagementRow, engagement_id)
        labels = {
            str(item.get("type")): item.get("label")
            for item in (engagement.value_streams_config if engagement else None) or []
            if isinstance(item, dict)
        }
        return _EngagementRules(
            function_units=allowed_function_units(session, engagement_id),
            process_labels={
                stream: labels.get(stream) or STREAM_LABELS.get(stream, stream)
                for stream in sorted(
                    usable_streams(session, engagement_id) | {stream_type}
                )
            },
        )


def _require_valid_class(
    rules: _EngagementRules, uri: str, label: str | None, function_unit: str | None
) -> None:
    violations = validate_graph_shacl(
        build_class_candidate_graph(uri=uri, label=label, function_unit=function_unit),
        load_shapes(rules.function_units),
    )
    if violations:
        raise HTTPException(
            status_code=422,
            detail={
                "message": "SHACL validation failed",
                "violations": _serialize_violations(violations),
            },
        )


async def _name_graphs(engagement_id: str, rules: _EngagementRules) -> dict[str, str]:
    """Process label by graph, for every process whose names count.

    Each graph is filled first: one that was never opened is empty, and its
    names would pass as free.
    """
    streams = {fuseki.graph_uri(engagement_id, s): s for s in rules.process_labels}
    for graph_uri in streams.keys() - await fuseki.filled_graphs(list(streams)):
        stream = streams[graph_uri]
        origin, industry = await asyncio.to_thread(
            _stream_origin_and_industry, engagement_id, stream, DEFAULT_INDUSTRY
        )
        await _fill_if_empty(graph_uri, stream, origin, industry)
    return {graph: rules.process_labels[stream] for graph, stream in streams.items()}


async def _raise_if_name_taken(label: str, graphs: dict[str, str], here: str) -> None:
    """Say which process has the name, after a write that did not happen."""
    holder = await fuseki.name_holder(label, list(graphs))
    if holder:
        graph_uri, stored = holder
        raise HTTPException(
            status_code=409,
            detail=(
                f"“{stored}” already exists in {graphs[graph_uri]}. Use another "
                f"name, or add the process to it: “{label} ({graphs[here]})”."
            ),
        )


def _one_line(label: str) -> str:
    return " ".join(label.split())


@router.post("/{engagement_id}/{stream_type}/classes", response_model=OwlClassModel)
async def create_class(
    engagement_id: str,
    stream_type: str,
    payload: CreateClassRequest,
    actor: Actor = ActorDep,
) -> OwlClassModel:
    """Add a business concept. The server names its URI, not the client."""
    require_consultant(actor, "Only consultants may add business concepts")
    _validate_stream(stream_type)
    graph_uri = fuseki.graph_uri(engagement_id, stream_type)
    class_uri = f"http://ots.local/ontology/Concept_{uuid.uuid4().hex}"
    label = _one_line(payload.label)
    rules = await asyncio.to_thread(_engagement_rules, engagement_id, stream_type)
    _require_valid_class(rules, class_uri, label, payload.function_unit)

    try:
        await fuseki.ensure_dataset()
        graphs = await _name_graphs(engagement_id, rules)
        await fuseki.create_class(
            graph_uri, class_uri, label, payload.function_unit, list(graphs)
        )
        try:
            return await _class_or_404(engagement_id, graph_uri, class_uri)
        except HTTPException:
            await _raise_if_name_taken(label, graphs, graph_uri)
            raise
    except FusekiError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error


@router.patch("/{engagement_id}/{stream_type}/classes", response_model=OwlClassModel)
async def update_class(
    engagement_id: str,
    stream_type: str,
    payload: UpdateClassRequest,
    actor: Actor = ActorDep,
) -> OwlClassModel:
    _validate_stream(stream_type)
    graph_uri = fuseki.graph_uri(engagement_id, stream_type)

    try:
        current = await _require_class_scope(actor, graph_uri, payload.uri)
        # None leaves a field as it is; an empty function takes the owner off.
        label = _one_line(
            payload.label if payload.label is not None else current["label"]
        )
        function_unit = (
            payload.function_unit
            if payload.function_unit is not None
            else current.get("functionUnit")
        )
        rules = await asyncio.to_thread(_engagement_rules, engagement_id, stream_type)
        _require_valid_class(rules, payload.uri, label, function_unit)
        if payload.function_unit is not None:
            require_edit_element(actor, payload.function_unit)
        # A name that only changes its case or spacing is still this concept's.
        renamed = label.lower() != _one_line(current["label"]).lower()
        graphs = await _name_graphs(engagement_id, rules) if renamed else {}
        await fuseki.update_class(
            graph_uri, payload.uri, label, function_unit, list(graphs)
        )
        saved = await _class_or_404(engagement_id, graph_uri, payload.uri)
        if saved.label != label:
            await _raise_if_name_taken(label, graphs, graph_uri)
            raise HTTPException(
                status_code=409,
                detail="Someone else changed this concept just now. Try again.",
            )
        return saved
    except FusekiError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error


@router.post(
    "/{engagement_id}/{stream_type}/validate",
    response_model=OntologyValidateResponse,
)
async def validate_ontology_stream(
    engagement_id: str,
    stream_type: str,
) -> OntologyValidateResponse:
    _validate_stream(stream_type)
    graph_uri = fuseki.graph_uri(engagement_id, stream_type)
    rules = await asyncio.to_thread(_engagement_rules, engagement_id, stream_type)

    try:
        await fuseki.ensure_dataset()
        payload = await _load_ontology_payload(
            graph_uri, stream_type, engagement_id=engagement_id
        )
        violations = validate_graph_shacl(
            _class_validation_graph(list(payload["classes"])),
            load_shapes(rules.function_units),
        )
        return OntologyValidateResponse(
            valid=not violations,
            violations=_serialize_violations(violations),
        )
    except FusekiError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error


def _process_task_ids(engagement_id: str, stream_type: str) -> set[str]:
    """Ids in the stored process, or in the baseline file when nothing is stored."""
    with get_session() as session:
        state = session.get(ProcessStateRow, (engagement_id, stream_type))
        if state and state.bpmn_xml:
            return {task["id"] for task in extract_tasks(state.bpmn_xml)}
        engagement = session.get(EngagementRow, engagement_id)
        if not engagement:
            return set()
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
            return set()
        industry = (stream_cfg or {}).get("sourceIndustry") or engagement.industry
    bpmn_path = fuseki.baseline_path(stream_type, str(industry)).with_suffix(".bpmn")
    if not bpmn_path.exists():
        return set()
    return {task["id"] for task in extract_tasks(bpmn_path.read_text(encoding="utf-8"))}


def _step_function_unit(
    engagement_id: str, stream_type: str, bpmn_element_id: str
) -> str | None:
    """Return the process element's function unit from Postgres meta, if any."""
    with get_session() as session:
        state = session.get(ProcessStateRow, (engagement_id, stream_type))
        if not state:
            return None
        entry = (state.element_meta or {}).get(bpmn_element_id) or {}
        unit = entry.get("functionUnit")
        return unit if isinstance(unit, str) and unit else None


@router.post("/{engagement_id}/{stream_type}/links", response_model=OwlClassModel)
async def create_link(
    engagement_id: str,
    stream_type: str,
    payload: LinkRequest,
    actor: Actor = ActorDep,
) -> OwlClassModel:
    _validate_stream(stream_type)
    graph_uri = fuseki.graph_uri(engagement_id, stream_type)

    try:
        await _require_class_scope(actor, graph_uri, payload.class_uri)
        task_ids = await asyncio.to_thread(
            _process_task_ids, engagement_id, stream_type
        )
        if bpmn_step_status(payload.bpmn_element_id, task_ids) != "ready":
            raise HTTPException(
                status_code=422,
                detail="That step is not in this stream's process.",
            )
        # PB-132: reads the process state, so it runs in a thread.
        unit = await asyncio.to_thread(
            _step_function_unit, engagement_id, stream_type, payload.bpmn_element_id
        )
        require_edit_element(actor, unit)
        await fuseki.set_link(graph_uri, payload.class_uri, payload.bpmn_element_id)
        return await _class_or_404(engagement_id, graph_uri, payload.class_uri)
    except FusekiError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error


@router.post(
    "/{engagement_id}/{stream_type}/links/unlink", response_model=OwlClassModel
)
async def unlink(
    engagement_id: str,
    stream_type: str,
    payload: UnlinkRequest,
    actor: Actor = ActorDep,
) -> OwlClassModel:
    _validate_stream(stream_type)
    graph_uri = fuseki.graph_uri(engagement_id, stream_type)

    try:
        await _require_class_scope(actor, graph_uri, payload.class_uri)
        # PB-132: reads the process state, so it runs in a thread.
        unit = await asyncio.to_thread(
            _step_function_unit, engagement_id, stream_type, payload.bpmn_element_id
        )
        require_edit_element(actor, unit)
        await fuseki.remove_class_link(
            graph_uri,
            payload.class_uri,
            payload.bpmn_element_id,
        )
        return await _class_or_404(engagement_id, graph_uri, payload.class_uri)
    except FusekiError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error


@router.post(
    "/{engagement_id}/{stream_type}/concept-mapping", response_model=OwlClassModel
)
async def map_concept(
    engagement_id: str,
    stream_type: str,
    payload: ConceptMappingRequest,
    actor: Actor = ActorDep,
) -> OwlClassModel:
    _validate_stream(stream_type)
    graph_uri = fuseki.graph_uri(engagement_id, stream_type)

    try:
        await _require_class_scope(actor, graph_uri, payload.class_uri)
        await fuseki.set_concept_mapping(
            graph_uri, payload.class_uri, payload.concept_uri
        )
        return await _class_or_404(engagement_id, graph_uri, payload.class_uri)
    except FusekiError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error


@router.post(
    "/{engagement_id}/{stream_type}/concept-mapping/remove",
    response_model=OwlClassModel,
)
async def unmap_concept(
    engagement_id: str,
    stream_type: str,
    payload: ConceptMappingRequest,
    actor: Actor = ActorDep,
) -> OwlClassModel:
    _validate_stream(stream_type)
    graph_uri = fuseki.graph_uri(engagement_id, stream_type)

    try:
        await _require_class_scope(actor, graph_uri, payload.class_uri)
        await fuseki.remove_concept_mapping(
            graph_uri, payload.class_uri, payload.concept_uri
        )
        return await _class_or_404(engagement_id, graph_uri, payload.class_uri)
    except FusekiError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error


@router.post(
    "/{engagement_id}/{stream_type}/seeds/promote",
    response_model=OwlClassModel,
)
async def promote_seed(
    engagement_id: str,
    stream_type: str,
    payload: ConceptMappingRequest,
    actor: Actor = ConsultantDep,
) -> OwlClassModel:
    _validate_stream(stream_type)
    graph_uri = fuseki.graph_uri(engagement_id, stream_type)

    try:
        await _require_class_scope(actor, graph_uri, payload.class_uri)
        await fuseki.promote_seed(
            engagement_id,
            stream_type,
            payload.class_uri,
            payload.concept_uri,
        )
        return await _class_or_404(engagement_id, graph_uri, payload.class_uri)
    except FusekiError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error


@router.post(
    "/{engagement_id}/{stream_type}/seeds/demote",
    response_model=OwlClassModel,
)
async def demote_seed(
    engagement_id: str,
    stream_type: str,
    payload: ConceptMappingRequest,
    actor: Actor = ConsultantDep,
) -> OwlClassModel:
    _validate_stream(stream_type)
    graph_uri = fuseki.graph_uri(engagement_id, stream_type)

    try:
        await _require_class_scope(actor, graph_uri, payload.class_uri)
        await fuseki.demote_seed(
            engagement_id,
            stream_type,
            payload.class_uri,
            payload.concept_uri,
        )
        return await _class_or_404(engagement_id, graph_uri, payload.class_uri)
    except FusekiError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error


@router.post("/{engagement_id}/{stream_type}/goal-links", response_model=OwlClassModel)
async def link_goal(
    engagement_id: str,
    stream_type: str,
    payload: GoalLinkRequest,
    actor: Actor = ActorDep,
) -> OwlClassModel:
    """Assert ots:supportsGoal: this class supports a teleology row (goal)."""
    _validate_stream(stream_type)
    graph_uri = fuseki.graph_uri(engagement_id, stream_type)

    try:
        await _require_class_scope(actor, graph_uri, payload.class_uri)
        await fuseki.set_goal_link(
            graph_uri, payload.class_uri, payload.teleology_row_id
        )
        return await _class_or_404(engagement_id, graph_uri, payload.class_uri)
    except FusekiError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error


@router.post(
    "/{engagement_id}/{stream_type}/goal-links/remove", response_model=OwlClassModel
)
async def unlink_goal(
    engagement_id: str,
    stream_type: str,
    payload: GoalLinkRequest,
    actor: Actor = ActorDep,
) -> OwlClassModel:
    _validate_stream(stream_type)
    graph_uri = fuseki.graph_uri(engagement_id, stream_type)

    try:
        await _require_class_scope(actor, graph_uri, payload.class_uri)
        await fuseki.remove_goal_link(
            graph_uri, payload.class_uri, payload.teleology_row_id
        )
        return await _class_or_404(engagement_id, graph_uri, payload.class_uri)
    except FusekiError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error


async def _class_or_404(
    engagement_id: str, graph_uri: str, class_uri: str
) -> OwlClassModel:
    match = await fuseki.fetch_class(graph_uri, class_uri)
    if not match:
        raise HTTPException(status_code=404, detail="Class not found")
    enriched = await fuseki.enrich_equivalent_seeds(engagement_id, [match])
    return OwlClassModel(**enriched[0])


def _validate_stream(stream_type: str) -> None:
    validate_stream_or_custom(stream_type)


def _stream_origin_and_industry(
    engagement_id: str, stream_type: str, fallback_industry: str
) -> tuple[str | None, str]:
    """Return (origin, industry) for baseline resolution. Custom → origin=custom."""
    with get_session() as session:
        engagement = session.get(EngagementRow, engagement_id)
        if not engagement:
            return (
                "custom" if is_custom_stream_type(stream_type) else None,
                fallback_industry,
            )
        cfg = next(
            (
                item
                for item in (engagement.value_streams_config or [])
                if isinstance(item, dict) and item.get("type") == stream_type
            ),
            None,
        )
        if is_custom_stream_type(stream_type) or (
            cfg and cfg.get("origin") == "custom"
        ):
            return "custom", engagement.industry
        if cfg and cfg.get("origin") == "copied" and cfg.get("sourceIndustry"):
            return "copied", str(cfg["sourceIndustry"])
        return (cfg or {}).get("origin"), engagement.industry or fallback_industry
