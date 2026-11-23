"""Integration tests for Step 1 (Scope & Enterprise Directory) API contracts.

Design: .agent-rfc/designs/wizard-step1-scope-directory.md
"""

from __future__ import annotations

import importlib
import os
import sys
import uuid
from pathlib import Path
from types import SimpleNamespace

import psycopg
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from psycopg import sql
from sqlmodel import SQLModel

API_DIR = Path(__file__).resolve().parents[1]
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

ADMIN_DB_URL = "postgresql://ots:ots@localhost:5434/postgres"
MODULE_NAMES = [
    "auth",
    "db_models",
    "stream_ids",
    "function_units",
    "profiles",
    "models",
    "db",
    "audit",
    "scope",
    "agent_schedule",
    "fuseki_client",
    "fuseki_safe",
    "engagements_router",
    "process_router",
]


def _clear_api_modules() -> None:
    for name in MODULE_NAMES:
        sys.modules.pop(name, None)
        sys.modules.pop(f"services.api.{name}", None)
    SQLModel.metadata.clear()


def _drop_database(db_name: str) -> None:
    with psycopg.connect(ADMIN_DB_URL, autocommit=True) as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT pg_terminate_backend(pid)
            FROM pg_stat_activity
            WHERE datname = %s AND pid <> pg_backend_pid()
            """,
            (db_name,),
        )
        cur.execute(
            sql.SQL("DROP DATABASE IF EXISTS {}").format(sql.Identifier(db_name))
        )


@pytest.fixture(scope="module")
def step1_api() -> SimpleNamespace:
    db_name = f"ots_step1_{uuid.uuid4().hex[:8]}"
    with psycopg.connect(ADMIN_DB_URL, autocommit=True) as conn, conn.cursor() as cur:
        cur.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(db_name)))

    prev_db = os.environ.get("OTS_DATABASE_URL")
    prev_auth = os.environ.get("OTS_AUTH_MODE")
    os.environ["OTS_DATABASE_URL"] = (
        f"postgresql+psycopg://ots:ots@localhost:5434/{db_name}"
    )
    os.environ["OTS_AUTH_MODE"] = "off"

    _clear_api_modules()
    imported: dict[str, object] = {}
    for name in MODULE_NAMES:
        module = importlib.import_module(f"services.api.{name}")
        imported[name] = module
        sys.modules[name] = module
    imported["db"].init_db()

    app = FastAPI()
    app.include_router(imported["engagements_router"].router)
    app.include_router(imported["process_router"].router)
    client = TestClient(app)

    try:
        yield SimpleNamespace(
            client=client,
            db=imported["db"],
            db_models=imported["db_models"],
            fuseki=imported["process_router"].fuseki,
        )
    finally:
        client.close()
        _clear_api_modules()
        if prev_db is None:
            os.environ.pop("OTS_DATABASE_URL", None)
        else:
            os.environ["OTS_DATABASE_URL"] = prev_db
        if prev_auth is None:
            os.environ.pop("OTS_AUTH_MODE", None)
        else:
            os.environ["OTS_AUTH_MODE"] = prev_auth
        _drop_database(db_name)


def test_create_engagement_auto_loads_native_and_drops_demo_names(
    step1_api: SimpleNamespace,
) -> None:
    res = step1_api.client.post(
        "/api/v1/engagements",
        json={"name": "Step 1 Discovery", "client": "Northstar", "industry": "telecom"},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["industry"] == "telecom"
    assert len(data["valueStreams"]) == 5
    assert all(s["baselineLoaded"] is True for s in data["valueStreams"])
    assert all(s["origin"] == "native" for s in data["valueStreams"])
    assert all(s["sourceIndustry"] == "telecom" for s in data["valueStreams"])
    assert len(data["enterpriseFunctions"]) >= 5
    assert all(p["displayName"] != "Alex Morgan" for p in data["participants"])
    assert data["participants"][0]["displayName"] == "Consultant"


def test_copied_vertical_template_and_custom_blank_process_resolve_bpmn(
    step1_api: SimpleNamespace,
) -> None:
    created = step1_api.client.post(
        "/api/v1/engagements",
        json={"name": "Matrix Test", "client": "Vanguard", "industry": "telecom"},
    ).json()
    eng_id = created["id"]

    patch_res = step1_api.client.patch(
        f"/api/v1/engagements/{eng_id}/config",
        json={
            "industry": "telecom",
            "enterpriseFunctions": created["enterpriseFunctions"],
            "valueStreams": [
                {
                    "type": "o2c",
                    "label": "Order to Cash",
                    "enabled": True,
                    "origin": "copied",
                    "sourceIndustry": "retail",
                },
                {
                    "type": "p2p",
                    "label": "Procure to Pay",
                    "enabled": True,
                    "origin": "native",
                    "sourceIndustry": "telecom",
                },
                {
                    "type": "custom-claims-intake",
                    "label": "Claims Intake",
                    "enabled": True,
                    "origin": "custom",
                    "sourceIndustry": None,
                },
            ],
            "autoLoadTemplates": True,
        },
    )
    assert patch_res.status_code == 200
    updated = patch_res.json()
    by_type = {s["type"]: s for s in updated["valueStreams"]}
    assert by_type["o2c"]["origin"] == "copied"
    assert by_type["o2c"]["sourceIndustry"] == "retail"
    assert by_type["custom-claims-intake"]["origin"] == "custom"
    assert by_type["custom-claims-intake"]["sourceIndustry"] is None
    assert by_type["custom-claims-intake"]["baselineLoaded"] is True

    # Copied O2C resolves retail baseline BPMN instead of telecom.
    retail_xml = (
        step1_api.fuseki.baseline_path("o2c", "retail").with_suffix(".bpmn").read_text(
            encoding="utf-8"
        )
    )
    o2c_state = step1_api.client.get(f"/api/v1/process/{eng_id}/o2c")
    assert o2c_state.status_code == 200
    assert o2c_state.json()["bpmnXml"] == retail_xml

    # Blank custom process seeds minimal valid BPMN without needing a baseline file.
    custom_state = step1_api.client.get(
        f"/api/v1/process/{eng_id}/custom-claims-intake"
    )
    assert custom_state.status_code == 200
    assert 'name="Claims Intake"' in custom_state.json()["bpmnXml"]
    assert "<bpmn:startEvent" in custom_state.json()["bpmnXml"]


def test_enterprise_functions_rename_add_delete_and_409_in_use_guard(
    step1_api: SimpleNamespace,
) -> None:
    created = step1_api.client.post(
        "/api/v1/engagements",
        json={"name": "Fn Directory Test", "client": "Helios", "industry": "generic"},
    ).json()
    eng_id = created["id"]

    # Rename customer_care -> Member Experience, add custom function, remove unused 'hr'.
    next_fns = [
        (
            {**fn, "label": "Member Experience"}
            if fn["id"] == "customer_care"
            else fn
        )
        for fn in created["enterpriseFunctions"]
        if fn["id"] != "hr"
    ]
    next_fns.append(
        {
            "id": "custom-clinical-ops",
            "label": "Clinical Operations",
            "standardId": None,
            "isCustom": True,
            "token": "fn-operations",
        }
    )

    patch_res = step1_api.client.patch(
        f"/api/v1/engagements/{eng_id}/config",
        json={
            "enterpriseFunctions": next_fns,
            "valueStreams": created["valueStreamConfig"],
        },
    )
    assert patch_res.status_code == 200
    fn_by_id = {f["id"]: f for f in patch_res.json()["enterpriseFunctions"]}
    assert fn_by_id["customer_care"]["label"] == "Member Experience"
    assert fn_by_id["custom-clinical-ops"]["isCustom"] is True
    assert "hr" not in fn_by_id

    # Tag a process step with custom-clinical-ops so it becomes in-use.
    tag_res = step1_api.client.patch(
        f"/api/v1/process/{eng_id}/o2c/elements/Task_1",
        json={"functionUnit": "custom-clinical-ops"},
    )
    assert tag_res.status_code == 200

    # Read engagement back: usageCount must be 1 for custom-clinical-ops.
    refetched = step1_api.client.get(f"/api/v1/engagements/{eng_id}").json()
    refetched_by_id = {f["id"]: f for f in refetched["enterpriseFunctions"]}
    assert refetched_by_id["custom-clinical-ops"]["usageCount"] == 1
    assert refetched_by_id["sales"]["usageCount"] == 0

    # Attempting to delete custom-clinical-ops must fail closed with 409 Conflict.
    without_custom = [
        f for f in refetched["enterpriseFunctions"] if f["id"] != "custom-clinical-ops"
    ]
    conflict_res = step1_api.client.patch(
        f"/api/v1/engagements/{eng_id}/config",
        json={
            "enterpriseFunctions": without_custom,
            "valueStreams": refetched["valueStreamConfig"],
        },
    )
    assert conflict_res.status_code == 409
    assert "custom-clinical-ops" in conflict_res.text


def test_step1_validation_rejects_invalid_copied_vertical_and_custom_slug(
    step1_api: SimpleNamespace,
) -> None:
    created = step1_api.client.post(
        "/api/v1/engagements",
        json={"name": "Validation Test", "client": "Apex", "industry": "generic"},
    ).json()
    eng_id = created["id"]

    bad_copied = step1_api.client.patch(
        f"/api/v1/engagements/{eng_id}/config",
        json={
            "enterpriseFunctions": created["enterpriseFunctions"],
            "valueStreams": [
                {
                    "type": "o2c",
                    "label": "Order to Cash",
                    "enabled": True,
                    "origin": "copied",
                    "sourceIndustry": "nonexistent_vertical",
                }
            ],
        },
    )
    assert bad_copied.status_code == 422

    bad_custom = step1_api.client.patch(
        f"/api/v1/engagements/{eng_id}/config",
        json={
            "enterpriseFunctions": created["enterpriseFunctions"],
            "valueStreams": [
                {
                    "type": "bad slug!",
                    "label": "Broken",
                    "enabled": True,
                    "origin": "custom",
                    "sourceIndustry": None,
                }
            ],
        },
    )
    assert bad_custom.status_code == 422


def test_progress_exposes_7_step_wizard_flags_and_legacy_aliases(
    step1_api: SimpleNamespace,
) -> None:
    created = step1_api.client.post(
        "/api/v1/engagements",
        json={"name": "Progress Test", "client": "Orion", "industry": "generic"},
    ).json()
    eng_id = created["id"]

    progress = step1_api.client.get(f"/api/v1/engagements/{eng_id}/progress").json()
    assert progress["scope"] is True
    assert progress["streams"] is True
    assert progress["currentFlow"] is False
    assert progress["dataModel"] is False
    assert progress["targetState"] is False
    assert progress["gapAnalysis"] is False
    assert progress["initiatives"] is False
    assert progress["handoff"] is False
    assert progress["firstLoadedStream"] == "o2c"


# ── Pure unit tests (no Postgres required) ───────────────────────────────────


def test_unit_stream_ids_and_blank_bpmn_seeding() -> None:
    from process_router import _blank_bpmn_xml
    from stream_ids import (
        is_custom_stream_type,
        validate_stream_or_custom,
    )

    assert is_custom_stream_type("custom-claims-intake") is True
    assert is_custom_stream_type("o2c") is False
    assert is_custom_stream_type("custom_bad!") is False
    assert validate_stream_or_custom("o2c") == "o2c"
    assert validate_stream_or_custom("custom-claims-intake") == "custom-claims-intake"

    xml = _blank_bpmn_xml("custom-claims-intake", "Claims & Appeals")
    assert 'name="Claims &amp; Appeals"' in xml
    assert "<bpmn:startEvent" in xml


def test_unit_audit_actor_fallback_removes_demo_name() -> None:
    import audit as api_audit

    consultant = api_audit.get_actor(
        authorization=None,
        user_id=None,
        user_name=None,
        user_role="consultant",
        function_units_header=None,
    )
    assert consultant.name == "Consultant"
    assert consultant.name != "Alex Morgan"

    stakeholder = api_audit.get_actor(
        authorization=None,
        user_id=None,
        user_name=None,
        user_role="stakeholder",
        function_units_header=None,
    )
    assert stakeholder.name == "Stakeholder"
    assert stakeholder.name != "Jordan Lee"


def test_unit_normalize_config_enforces_409_in_use_and_provenance() -> None:
    from db_models import EngagementRow
    from engagements_router import (
        EnterpriseFunctionInput,
        UpdateEngagementConfigRequest,
        ValueStreamConfigModel,
        _normalize_config,
    )
    from fastapi import HTTPException

    row = EngagementRow(
        id="eng-unit",
        name="Unit",
        client="Test",
        industry="telecom",
        status="draft",
        participants=[],
        function_units=["sales", "finance"],
        enterprise_functions=[
            {
                "id": "sales",
                "label": "Sales",
                "standardId": "sales",
                "isCustom": False,
                "token": "fn-sales",
            },
            {
                "id": "finance",
                "label": "Finance",
                "standardId": "finance",
                "isCustom": False,
                "token": "fn-finance",
            },
        ],
        value_streams_config=[],
        created_at="",
        updated_at="",
    )

    # Deleting referenced function fails with 409 Conflict.
    with pytest.raises(HTTPException) as exc_info:
        _normalize_config(
            UpdateEngagementConfigRequest(
                enterpriseFunctions=[
                    EnterpriseFunctionInput(
                        id="finance",
                        label="Finance",
                        standardId="finance",
                        isCustom=False,
                        token="fn-finance",
                    )
                ],
                valueStreams=[
                    ValueStreamConfigModel(
                        type="o2c",
                        label="Order to Cash",
                        enabled=True,
                        origin="native",
                        sourceIndustry="telecom",
                    )
                ],
            ),
            current_row=row,
            usage={"sales": 3, "finance": 0},
        )
    assert exc_info.value.status_code == 409
    assert "sales (3)" in str(exc_info.value.detail)

    # Copied cross-vertical + custom blank process + renamed function + custom function succeed.
    industry, units, fns, streams = _normalize_config(
        UpdateEngagementConfigRequest(
            industry="telecom",
            enterpriseFunctions=[
                EnterpriseFunctionInput(
                    id="sales",
                    label="Commercial",
                    standardId="sales",
                    isCustom=False,
                    token="fn-sales",
                ),
                EnterpriseFunctionInput(
                    id="custom-risk-ops",
                    label="Risk Ops",
                    standardId=None,
                    isCustom=True,
                    token="fn-operations",
                ),
            ],
            valueStreams=[
                ValueStreamConfigModel(
                    type="o2c",
                    label="Order to Cash",
                    enabled=True,
                    origin="copied",
                    sourceIndustry="retail",
                ),
                ValueStreamConfigModel(
                    type="custom-intake",
                    label="Custom Intake",
                    enabled=True,
                    origin="custom",
                    sourceIndustry=None,
                ),
            ],
        ),
        current_row=row,
        usage={"sales": 1, "finance": 0},
    )
    assert industry == "telecom"
    assert units == ["sales", "custom-risk-ops"]
    assert fns[0]["label"] == "Commercial"
    assert fns[1]["isCustom"] is True
    assert streams[0]["origin"] == "copied"
    assert streams[0]["sourceIndustry"] == "retail"
    assert streams[1]["origin"] == "custom"
    assert streams[1]["sourceIndustry"] is None

