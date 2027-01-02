from __future__ import annotations

import asyncio
import json
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, Request, Response
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware

logger = logging.getLogger(__name__)

# Repo-root .env (ANTHROPIC_API_KEY etc.); real env vars take precedence.
load_dotenv(Path(__file__).resolve().parents[2] / ".env")

from agents_router import router as agents_router
from alignment_router import router as alignment_router
from audit import router as audit_router
from auth import refuse_auth_off_outside_dev
from comments_router import router as comments_router
from connectors_router import router as connectors_router
from db import init_db, postgres_state
from engagements_router import clear_graphs_left_behind
from engagements_router import router as engagements_router
from evidence_router import router as evidence_router
from export_router import router as export_router
from handoff_router import router as handoff_router
from fuseki_client import FusekiClient
from gaps_router import router as gaps_router
from inventory_router import router as inventory_router
from llm import provider as llm_provider
from models import HealthResponse
from ontology_router import router as ontology_router
from process_model_router import router as process_model_router
from process_router import router as process_router
from profiles_router import router as profiles_router
from reality_router import router as reality_router
from solutions_router import router as solutions_router
from teleology_router import router as teleology_router
from verdicts_router import router as verdicts_router

fuseki = FusekiClient()


@asynccontextmanager
async def lifespan(_: FastAPI):
    refuse_auth_off_outside_dev()
    llm_provider()  # Raises on a typo, or on the stub outside a dev profile.
    try:
        if await fuseki.ping():
            await fuseki.ensure_dataset()
    except Exception:
        logger.warning("fuseki startup check failed", exc_info=True)
    try:
        init_db()
    except Exception:
        # The process stays up. This log is not a healthy state.
        # /health reports postgres down until SELECT 1 succeeds.
        logger.warning("postgres init failed", exc_info=True)
    try:
        cleared = await clear_graphs_left_behind()
        if cleared:
            # A warning because info is not printed: data was removed.
            logger.warning("cleared graphs of deleted engagements: %s", cleared)
    except Exception:
        # Tried again at the next start: the audit event stays.
        logger.warning("graphs of deleted engagements not cleared", exc_info=True)
    yield


app = FastAPI(title="OTS API", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"http://(localhost|127\.0\.0\.1):\d+",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(RequestValidationError)
async def refused(_: Request, error: RequestValidationError) -> Response:
    """FastAPI's own answer, in ASCII.

    It quotes what was sent, and half of a surrogate pair, which JSON allows,
    cannot be written as UTF-8: the refusal itself became a 500.
    """
    detail = jsonable_encoder(error.errors())
    return Response(
        json.dumps({"detail": detail}), status_code=422, media_type="application/json"
    )


app.include_router(ontology_router)
app.include_router(engagements_router)
app.include_router(process_router)
app.include_router(inventory_router)
app.include_router(gaps_router)
app.include_router(comments_router)
app.include_router(teleology_router)
app.include_router(verdicts_router)
app.include_router(audit_router)
app.include_router(export_router)
app.include_router(handoff_router)
app.include_router(connectors_router)
app.include_router(agents_router)
app.include_router(alignment_router)
app.include_router(reality_router)
app.include_router(solutions_router)
app.include_router(profiles_router)
app.include_router(process_model_router)
app.include_router(evidence_router)


def health_verdict(fuseki_up: bool, postgres: str) -> tuple[str, int]:
    """`ok` only when both checks passed. Any other Postgres value is 503."""
    if postgres == "down":
        return "down", 503
    if postgres != "ok":
        return "not_measured", 503
    if not fuseki_up:
        return "degraded", 200
    return "ok", 200


@app.get("/health", response_model=HealthResponse)
async def health(response: Response) -> HealthResponse:
    try:
        fuseki_up = await fuseki.ping()
    except Exception:
        logger.warning("fuseki health check failed", exc_info=True)
        fuseki_up = False
    postgres = await asyncio.to_thread(postgres_state)
    status, code = health_verdict(fuseki_up, postgres)
    response.status_code = code
    return HealthResponse(status=status, fuseki=fuseki_up, postgres=postgres)
