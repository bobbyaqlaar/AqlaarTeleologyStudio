from __future__ import annotations

import asyncio
import logging
import re
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass

from audit import Actor, ActorDep, record_audit
from db import get_session
from db_models import (
    ConnectorMappingRow,
    EngagementRow,
    MethodParamRow,
    MethodRow,
    ProcessGlobalRow,
    ProcessStateRow,
    TeleologyRowDB,
)
from fastapi import APIRouter, Depends, HTTPException, Query

from membership import gate_engagement_access
from fastapi.responses import Response
from fuseki_client import (
    ADDED_CONCEPT_PREFIX,
    DEFAULT_INDUSTRY,
    FusekiClient,
    FusekiError,
)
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
    RemoveClassRequest,
    ShaclViolationModel,
    ThesaurusConceptModel,
    UnlinkRequest,
    UpdateClassRequest,
)
from rdflib import Graph
from sqlmodel import col, or_, select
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
logger = logging.getLogger(__name__)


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
        initialized = force or count == 0

        if initialized:
            require_consultant(
                actor,
                "Only consultants may force-reload ontology baselines"
                if force
                else "Only consultants may initialize ontology baselines",
            )
            if origin == "custom":
                await fuseki.seed_blank_ontology(graph_uri, stream_type)
            else:
                await fuseki.load_baseline(graph_uri, stream_type, resolved_industry)
            change = "reloaded" if count else "loaded"
            async with _recorded(actor, engagement_id, stream_type, change):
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

    return await fuseki.fetch_ontology(graph_uri)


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


async def _record_change(
    actor: Actor,
    engagement_id: str,
    stream_type: str,
    change: str,
    uri: str | None = None,
    detail: dict[str, str] | None = None,
) -> None:
    """Put a change that is already in the graph in the audit trail (PB-175).

    The graph and the trail are two databases, so this can fail alone. The
    change stays, and both the answer and the log say what is missing.
    """
    entry = {
        "action": f"ontology.{change}",
        "artefact_type": "concept" if uri else "ontology",
        "artefact_id": uri or stream_type,
        "engagement_id": engagement_id,
        "detail": {**(detail or {}), "streamType": stream_type},
    }

    def _write() -> None:
        with get_session() as session:
            record_audit(session, actor, **entry)
            session.commit()

    try:
        await asyncio.to_thread(_write)
    except Exception as error:
        logger.exception("Not in the audit trail: %s by %s", entry, actor)
        raise HTTPException(
            status_code=500,
            detail={
                "message": "The change was saved, but it could not be written to the "
                "audit trail. Reload the page to see the change, and tell the "
                "person who looks after the studio.",
                "saved": True,
            },
        ) from error


@asynccontextmanager
async def _recorded(
    actor: Actor,
    engagement_id: str,
    stream_type: str,
    change: str | None,
    uri: str | None = None,
    detail: dict[str, str] | None = None,
) -> AsyncIterator[None]:
    """Reads a change back from the graph, then records it. None is no change.

    A refusal inside means that nothing was written. A graph that cannot be read
    back may have changed, so that is recorded: an entry too many is better than
    a change nobody can trace.
    """

    async def _keep() -> None:
        if change:
            await _record_change(actor, engagement_id, stream_type, change, uri, detail)

    try:
        yield
    except FusekiError:
        await _keep()
        raise
    await _keep()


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
    class_uri = f"{ADDED_CONCEPT_PREFIX}{uuid.uuid4().hex}"
    label = _one_line(payload.label)
    rules = await asyncio.to_thread(_engagement_rules, engagement_id, stream_type)
    _require_valid_class(rules, class_uri, label, payload.function_unit)

    try:
        await fuseki.ensure_dataset()
        graphs = await _name_graphs(engagement_id, rules)
        await fuseki.create_class(
            graph_uri, class_uri, label, payload.function_unit, list(graphs)
        )
        async with _recorded(
            actor,
            engagement_id,
            stream_type,
            "concept_added",
            class_uri,
            {"concept": label},
        ):
            try:
                added = await _class_or_404(engagement_id, graph_uri, class_uri)
            except HTTPException:
                await _raise_if_name_taken(label, graphs, graph_uri)
                raise
        return added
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
        changes = "; ".join(
            f"{what}: {old or 'none'} → {new or 'none'}"
            for what, old, new in (
                ("name", current["label"], label),
                ("function", current.get("functionUnit"), function_unit),
            )
            if (old or None) != (new or None)
        )
        async with _recorded(
            actor,
            engagement_id,
            stream_type,
            "concept_changed" if changes else None,
            payload.uri,
            {"concept": label, "change": changes},
        ):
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


_OTS = "http://ots.local/ontology/"
_STEP = f"{_OTS}linkedBpmnElement"
_GOAL = f"{_OTS}supportsGoal"
_THESAURUS = f"{_OTS}mapsToConcept"
_SEED = "http://www.w3.org/2002/07/owl#equivalentClass"


@dataclass(frozen=True)
class _ConceptUse:
    # What is linked, by kind: (heading, how to take it off, names).
    kinds: list[tuple[str, str, list[str]]]
    # Ends of links whose target is gone. They do not count as use.
    dead_ends: list[str]


def _first_goal(row: TeleologyRowDB) -> str:
    return (row.goals or ["No goals captured yet"])[0]


def _thesaurus_name(concept_uri: str) -> str:
    return concept_uri.split("/thesaurus/")[-1]


def _concept_use(
    engagement_id: str, stream_type: str, uri: str, links: list[tuple[str, str]]
) -> _ConceptUse:
    """What keeps a concept, by the names the screens use."""
    ends: dict[str, list[str]] = {}
    for predicate, end in links:
        known = predicate in (_STEP, _GOAL, _THESAURUS, _SEED)
        ends.setdefault(predicate if known else "", []).append(end)

    xml = _process_xml(engagement_id, stream_type)
    names = {task["id"]: task["name"] for task in extract_tasks(xml)}
    # Any element, not only a plain task: a step can become a user task.
    ids = set(re.findall(r'\bid="([^"]*)"', xml))
    steps = [end for end in ends.get(_STEP, []) if end in ids]

    with get_session() as session:
        goal_rows = session.exec(
            select(TeleologyRowDB).where(
                TeleologyRowDB.engagement_id == engagement_id,
                TeleologyRowDB.stream_type == stream_type,
                col(TeleologyRowDB.id).in_(ends.get(_GOAL, [])),
            )
        ).all()
        goals = {row.id: _first_goal(row) for row in goal_rows}
        variables = session.exec(
            select(ProcessGlobalRow.name).where(
                ProcessGlobalRow.engagement_id == engagement_id,
                ProcessGlobalRow.concept_uri == uri,
            )
        ).all()
        params = session.exec(
            select(MethodRow.name, MethodParamRow.name)
            .where(MethodParamRow.method_id == MethodRow.id)
            .where(MethodParamRow.concept_uri == uri)
            .where(
                or_(
                    MethodRow.engagement_id == engagement_id,
                    col(MethodRow.engagement_id).is_(None),
                )
            )
        ).all()
        fields = session.exec(
            select(ConnectorMappingRow.source_field).where(
                ConnectorMappingRow.engagement_id == engagement_id,
                ConnectorMappingRow.target_type == "owl_class",
                # Typed by hand, and the concept list shows the short form.
                col(ConnectorMappingRow.target_field).in_(
                    [uri, uri.replace(_OTS, "ots:")]
                ),
            )
        ).all()

    mapped = ends.get(_THESAURUS, [])
    kinds = [
        ("Process steps", "unlink under Links", [names.get(s, s) for s in steps]),
        ("Goals", "unlink under Links", list(goals.values())),
        (
            "Thesaurus concepts",
            "remove the mapping",
            [_thesaurus_name(end) for end in mapped],
        ),
        (
            "Engagement seeds",
            "demote" if mapped else "map its thesaurus concept again, then demote",
            [end.rsplit("/", 1)[-1] for end in ends.get(_SEED, [])],
        ),
        (
            "Process model",
            "remove it or change its type",
            [*variables, *(f"{method}: {param}" for method, param in params)],
        ),
        ("Connector fields", "change the target", list(fields)),
        (
            "Other links",
            "made outside these screens",
            [end.rsplit("/", 1)[-1] for end in ends.get("", [])],
        ),
    ]
    return _ConceptUse(
        kinds=[kind for kind in kinds if kind[2]],
        dead_ends=[
            *(end for end in ends.get(_STEP, []) if end not in ids),
            *(end for end in ends.get(_GOAL, []) if end not in goals),
        ],
    )


@router.post("/{engagement_id}/{stream_type}/classes/remove", status_code=204)
async def remove_class(
    engagement_id: str,
    stream_type: str,
    payload: RemoveClassRequest,
    actor: Actor = ActorDep,
) -> None:
    """Remove a concept a consultant added, while nothing links to it (PB-156)."""
    require_consultant(actor, "Only consultants may remove business concepts")
    _validate_stream(stream_type)
    graph_uri = fuseki.graph_uri(engagement_id, stream_type)

    try:
        concept = await fuseki.fetch_class(graph_uri, payload.uri)
        if not concept:
            raise HTTPException(
                status_code=404, detail="This concept was already removed."
            )
        label = concept["label"]
        if not concept["addedByConsultant"]:
            raise HTTPException(
                status_code=409,
                detail=f"“{label}” came with the process. Only a concept that a "
                "consultant added can be removed.",
            )
        use = await asyncio.to_thread(
            _concept_use,
            engagement_id,
            stream_type,
            payload.uri,
            await fuseki.class_links(graph_uri, payload.uri),
        )
        if use.kinds:
            listed = " ".join(
                f"{heading}: {', '.join(f'“{name}”' for name in names)} ({undo})."
                for heading, undo, names in use.kinds
            )
            raise HTTPException(
                status_code=409, detail=f"“{label}” is in use. {listed}"
            )
        await fuseki.remove_class(graph_uri, payload.uri, use.dead_ends)
        async with _recorded(
            actor,
            engagement_id,
            stream_type,
            "concept_removed",
            payload.uri,
            {"concept": label},
        ):
            if await fuseki.fetch_class(graph_uri, payload.uri):
                raise HTTPException(
                    status_code=409,
                    detail=f"Someone linked to it just now, so “{label}” is in use. "
                    "Try again to see what links to it.",
                )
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


def _process_xml(engagement_id: str, stream_type: str) -> str:
    """The stored process, or the baseline file when nothing is stored."""
    with get_session() as session:
        state = session.get(ProcessStateRow, (engagement_id, stream_type))
        if state and state.bpmn_xml:
            return state.bpmn_xml
        engagement = session.get(EngagementRow, engagement_id)
        if not engagement:
            return ""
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
            return ""
        industry = (stream_cfg or {}).get("sourceIndustry") or engagement.industry
    bpmn_path = fuseki.baseline_path(stream_type, str(industry)).with_suffix(".bpmn")
    if not bpmn_path.exists():
        return ""
    return bpmn_path.read_text(encoding="utf-8")


def _process_tasks(engagement_id: str, stream_type: str) -> dict[str, str]:
    """Name by id of the steps."""
    xml = _process_xml(engagement_id, stream_type)
    return {task["id"]: task["name"] for task in extract_tasks(xml)}


def _goal_name(engagement_id: str, row_id: str) -> str:
    with get_session() as session:
        row = session.get(TeleologyRowDB, row_id)
        if row is None or row.engagement_id != engagement_id:
            return row_id
        return _first_goal(row)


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
        before = await _require_class_scope(actor, graph_uri, payload.class_uri)
        steps = await asyncio.to_thread(_process_tasks, engagement_id, stream_type)
        if bpmn_step_status(payload.bpmn_element_id, set(steps)) != "ready":
            raise HTTPException(
                status_code=422,
                detail="That step is not in this stream's process.",
            )
        # PB-132: reads the process state, so it runs in a thread.
        unit = await asyncio.to_thread(
            _step_function_unit, engagement_id, stream_type, payload.bpmn_element_id
        )
        require_edit_element(actor, unit)
        holders = await fuseki.step_holders(graph_uri, payload.bpmn_element_id)
        taken_from = ", ".join(
            name for uri, name in holders.items() if uri != payload.class_uri
        )
        await fuseki.set_link(graph_uri, payload.class_uri, payload.bpmn_element_id)
        return await _saved(
            actor,
            engagement_id,
            stream_type,
            "step_linked" if set(holders) != {payload.class_uri} else None,
            payload.class_uri,
            {
                "concept": before["label"],
                "step": steps[payload.bpmn_element_id],
                **({"takenFrom": taken_from} if taken_from else {}),
            },
        )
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
        before = await _require_class_scope(actor, graph_uri, payload.class_uri)
        # PB-132: reads the process state, so it runs in a thread.
        unit = await asyncio.to_thread(
            _step_function_unit, engagement_id, stream_type, payload.bpmn_element_id
        )
        require_edit_element(actor, unit)
        steps = await asyncio.to_thread(_process_tasks, engagement_id, stream_type)
        await fuseki.remove_class_link(
            graph_uri,
            payload.class_uri,
            payload.bpmn_element_id,
        )
        return await _saved(
            actor,
            engagement_id,
            stream_type,
            "step_unlinked"
            if payload.bpmn_element_id in before["linkedBpmnElements"]
            else None,
            payload.class_uri,
            {
                "concept": before["label"],
                "step": steps.get(payload.bpmn_element_id, payload.bpmn_element_id),
            },
        )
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
        before = await _require_class_scope(actor, graph_uri, payload.class_uri)
        await fuseki.set_concept_mapping(
            graph_uri, payload.class_uri, payload.concept_uri
        )
        return await _saved(
            actor,
            engagement_id,
            stream_type,
            None
            if payload.concept_uri in before["mappedConcepts"]
            else "thesaurus_mapped",
            payload.class_uri,
            {
                "concept": before["label"],
                "thesaurus": _thesaurus_name(payload.concept_uri),
            },
        )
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
        before = await _require_class_scope(actor, graph_uri, payload.class_uri)
        await fuseki.remove_concept_mapping(
            graph_uri, payload.class_uri, payload.concept_uri
        )
        return await _saved(
            actor,
            engagement_id,
            stream_type,
            "thesaurus_unmapped"
            if payload.concept_uri in before["mappedConcepts"]
            else None,
            payload.class_uri,
            {
                "concept": before["label"],
                "thesaurus": _thesaurus_name(payload.concept_uri),
            },
        )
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
        before = await _require_class_scope(actor, graph_uri, payload.class_uri)
        seed = await fuseki.promote_seed(
            engagement_id,
            stream_type,
            payload.class_uri,
            payload.concept_uri,
        )
        return await _saved(
            actor,
            engagement_id,
            stream_type,
            None if seed in before["equivalentSeeds"] else "seed_promoted",
            payload.class_uri,
            {
                "concept": before["label"],
                "thesaurus": _thesaurus_name(payload.concept_uri),
            },
        )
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
        before = await _require_class_scope(actor, graph_uri, payload.class_uri)
        seed = await fuseki.demote_seed(
            engagement_id,
            stream_type,
            payload.class_uri,
            payload.concept_uri,
        )
        return await _saved(
            actor,
            engagement_id,
            stream_type,
            "seed_demoted" if seed in before["equivalentSeeds"] else None,
            payload.class_uri,
            {
                "concept": before["label"],
                "thesaurus": _thesaurus_name(payload.concept_uri),
            },
        )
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
        before = await _require_class_scope(actor, graph_uri, payload.class_uri)
        goal = await asyncio.to_thread(
            _goal_name, engagement_id, payload.teleology_row_id
        )
        await fuseki.set_goal_link(
            graph_uri, payload.class_uri, payload.teleology_row_id
        )
        return await _saved(
            actor,
            engagement_id,
            stream_type,
            None
            if payload.teleology_row_id in before["supportsGoals"]
            else "goal_linked",
            payload.class_uri,
            {"concept": before["label"], "goal": goal},
        )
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
        before = await _require_class_scope(actor, graph_uri, payload.class_uri)
        goal = await asyncio.to_thread(
            _goal_name, engagement_id, payload.teleology_row_id
        )
        await fuseki.remove_goal_link(
            graph_uri, payload.class_uri, payload.teleology_row_id
        )
        return await _saved(
            actor,
            engagement_id,
            stream_type,
            "goal_unlinked"
            if payload.teleology_row_id in before["supportsGoals"]
            else None,
            payload.class_uri,
            {"concept": before["label"], "goal": goal},
        )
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


async def _saved(
    actor: Actor,
    engagement_id: str,
    stream_type: str,
    change: str | None,
    uri: str,
    detail: dict[str, str],
) -> OwlClassModel:
    """The concept as it is stored now, with the change to it recorded."""
    graph_uri = fuseki.graph_uri(engagement_id, stream_type)
    async with _recorded(actor, engagement_id, stream_type, change, uri, detail):
        saved = await _class_or_404(engagement_id, graph_uri, uri)
    return saved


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
