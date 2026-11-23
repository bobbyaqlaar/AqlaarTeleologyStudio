from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI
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
from db import init_db
from engagements_router import router as engagements_router
from export_router import router as export_router
from fuseki_client import FusekiClient
from gaps_router import router as gaps_router
from models import HealthResponse
from ontology_router import router as ontology_router
from process_model_router import router as process_model_router
from process_router import router as process_router
from profiles_router import router as profiles_router
from reality_router import router as reality_router
from solutions_router import router as solutions_router
from teleology_router import router as teleology_router

fuseki = FusekiClient()


@asynccontextmanager
async def lifespan(_: FastAPI):
    refuse_auth_off_outside_dev()
    try:
        if await fuseki.ping():
            await fuseki.ensure_dataset()
    except Exception:
        logger.warning("fuseki startup check failed", exc_info=True)
    try:
        init_db()
    except Exception:
        # Postgres still optional at startup. Endpoints that need it 500.
        # /health does not check Postgres yet (PB-065, PB-070 runbook).
        logger.warning("postgres init failed", exc_info=True)
    yield


app = FastAPI(title="OTS API", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"http://(localhost|127\.0\.0\.1):\d+",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(ontology_router)
app.include_router(engagements_router)
app.include_router(process_router)
app.include_router(gaps_router)
app.include_router(comments_router)
app.include_router(teleology_router)
app.include_router(audit_router)
app.include_router(export_router)
app.include_router(connectors_router)
app.include_router(agents_router)
app.include_router(alignment_router)
app.include_router(reality_router)
app.include_router(solutions_router)
app.include_router(profiles_router)
app.include_router(process_model_router)


@app.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    return HealthResponse(status="ok", fuseki=await fuseki.ping())
