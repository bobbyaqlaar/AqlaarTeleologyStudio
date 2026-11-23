"""Template store against a real Postgres (same harness style as siblings).

Asserts on stored rows and on the projection of what was read back.
"""

from __future__ import annotations

import copy
import importlib
import os
import sys
import threading
import time
import uuid
from pathlib import Path
from types import SimpleNamespace

import psycopg
import pytest
from psycopg import sql
from rdflib import Graph
from rdflib.compare import isomorphic
from sqlmodel import Session, SQLModel, func, select

from services.api.tests.template_fixtures import (
    GOLDEN_FILE,
    PACK_FILE,
    mini_raw,
    split_entities_and_flows,
)
from services.templates.pack_file import content_json, pack_from_dict
from services.templates.projector import project

API_DIR = Path(__file__).resolve().parents[1]
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

ADMIN_DB_URL = "postgresql://ots:ots@localhost:5434/postgres"
MODULE_NAMES = [
    "auth",
    "db_models",
    "stream_ids",
    "org_themes",
    "db",
    "audit",
    "template_store",
]


def _clear_modules() -> None:
    for name in MODULE_NAMES:
        sys.modules.pop(name, None)
        sys.modules.pop(f"services.api.{name}", None)
    SQLModel.metadata.clear()


@pytest.fixture(autouse=True)
def declared_tenant(monkeypatch: pytest.MonkeyPatch) -> None:
    """A shell TENANT_ID must not replace tenant.yaml on the span."""
    monkeypatch.setenv("TENANT_ID", "OntologyStudio")
    monkeypatch.setenv("AGENT_TENANT_ID", "other-tenant")
    monkeypatch.setenv("AGENT_PROJECT_NAME", "OtherProject")
    monkeypatch.setenv("AGENT_OWNER_ID", "other@example.com")


@pytest.fixture(scope="module")
def store_env() -> SimpleNamespace:
    db_name = f"ots_tpl_store_{uuid.uuid4().hex[:8]}"
    with psycopg.connect(ADMIN_DB_URL, autocommit=True) as conn:
        conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(db_name)))
    previous = os.environ.get("OTS_DATABASE_URL")
    os.environ["OTS_DATABASE_URL"] = (
        f"postgresql+psycopg://ots:ots@localhost:5434/{db_name}"
    )
    _clear_modules()
    modules = {}
    for name in MODULE_NAMES:
        module = importlib.import_module(f"services.api.{name}")
        sys.modules[name] = module
        modules[name] = module
    modules["db"].run_migrations()
    actor = modules["audit"].Actor(
        id="test:store", name="Store test", role="system", function_units=[]
    )
    try:
        yield SimpleNamespace(actor=actor, **modules)
    finally:
        modules["db"].engine.dispose()
        _clear_modules()
        if previous is None:
            os.environ.pop("OTS_DATABASE_URL", None)
        else:
            os.environ["OTS_DATABASE_URL"] = previous
        with psycopg.connect(ADMIN_DB_URL, autocommit=True) as conn:
            conn.execute(
                "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                "WHERE datname = %s AND pid <> pg_backend_pid()",
                (db_name,),
            )
            conn.execute(
                sql.SQL("DROP DATABASE IF EXISTS {}").format(sql.Identifier(db_name))
            )


def _raw(pack_id: str) -> dict:
    return mini_raw(pack_id)


def _count(session: Session, row_type, **where) -> int:  # noqa: ANN001
    statement = select(func.count()).select_from(row_type)
    for column, value in where.items():
        statement = statement.where(getattr(row_type, column) == value)
    return session.exec(statement).one()


def test_save_then_load_round_trips_and_projects_to_golden(
    store_env: SimpleNamespace,
) -> None:
    pack = pack_from_dict(_raw("rt"))
    with Session(store_env.db.engine) as session:
        stored = store_env.template_store.save_pack(session, pack, store_env.actor)
        assert stored.version == 1
    with Session(store_env.db.engine) as session:
        loaded = store_env.template_store.load_pack(session, "rt")
    assert loaded is not None and loaded.version == 1
    assert content_json(loaded) == content_json(pack)
    axiom = next(x for x in loaded.axioms if x.id == "rt-ax-invoice-refers-po")
    assert (
        axiom.plain_language
        == "Every Supplier invoice has at least one refers to that is a Purchase order."
    )
    # Golden uses unprefixed ids: compare after mapping the prefix away.
    projected = (
        project(loaded)
        .serialize(format="nt")
        .replace("http://ots.local/c/rt-", "http://ots.local/c/")
    )
    assert isomorphic(
        Graph().parse(data=projected, format="nt"),
        Graph().parse(GOLDEN_FILE, format="turtle"),
    )


def test_identical_replay_is_a_no_op(store_env: SimpleNamespace) -> None:
    rows = store_env.db_models
    pack = pack_from_dict(_raw("replay"))
    with Session(store_env.db.engine) as session:
        store_env.template_store.save_pack(session, pack, store_env.actor)
        before = (
            _count(session, rows.TemplateComponentRow, pack_id="replay"),
            _count(session, rows.TemplateAxiomRefRow),
            _count(session, rows.AuditEventRow, artefact_id="replay"),
        )
        again = store_env.template_store.save_pack(
            session, pack, store_env.actor
        )  # no expected_version
        after = (
            _count(session, rows.TemplateComponentRow, pack_id="replay"),
            _count(session, rows.TemplateAxiomRefRow),
            _count(session, rows.AuditEventRow, artefact_id="replay"),
        )
    assert again.version == 1
    assert before == after
    assert before[0] == 18


def test_changed_content_needs_the_current_version(store_env: SimpleNamespace) -> None:
    store = store_env.template_store
    raw = _raw("ver")
    with Session(store_env.db.engine) as session:
        store.save_pack(session, pack_from_dict(raw), store_env.actor)
    raw["name"] = "Renamed"
    changed = pack_from_dict(raw)
    with Session(store_env.db.engine) as session:
        with pytest.raises(store.StalePackVersion):
            store.save_pack(session, changed, store_env.actor)
        with pytest.raises(store.StalePackVersion):
            store.save_pack(session, changed, store_env.actor, expected_version=7)
        stored = store.save_pack(session, changed, store_env.actor, expected_version=1)
    assert stored.version == 2
    with Session(store_env.db.engine) as session:
        assert store.load_pack(session, "ver").name == "Renamed"


def test_invalid_new_pack_writes_nothing(store_env: SimpleNamespace) -> None:
    store, rows = store_env.template_store, store_env.db_models
    raw = _raw("bad")
    raw["edges"][0]["to"] = "nowhere"
    with Session(store_env.db.engine) as session:
        with pytest.raises(store.PackInvalid) as caught:
            store.save_pack(session, pack_from_dict(raw), store_env.actor)
        assert "dangling_endpoint" in {i.code for i in caught.value.issues}
        assert session.get(rows.TemplatePackRow, "bad") is None
        assert _count(session, rows.TemplateComponentRow, pack_id="bad") == 0


def test_invalid_change_keeps_the_stored_version(store_env: SimpleNamespace) -> None:
    store = store_env.template_store
    raw = _raw("keep")
    with Session(store_env.db.engine) as session:
        store.save_pack(session, pack_from_dict(raw), store_env.actor)
    broken = copy.deepcopy(raw)
    broken["components"] = [
        c for c in broken["components"] if c["id"] != "keep-sys-erp"
    ]
    with Session(store_env.db.engine) as session:
        with pytest.raises(store.PackInvalid):
            store.save_pack(
                session, pack_from_dict(broken), store_env.actor, expected_version=1
            )
        # The failed save released its lock: a valid save in the same session works.
        raw["status"] = "published"
        assert (
            store.save_pack(
                session, pack_from_dict(raw), store_env.actor, expected_version=1
            ).version
            == 2
        )
    with Session(store_env.db.engine) as session:
        assert any(
            c.id == "keep-sys-erp" for c in store.load_pack(session, "keep").components
        )


def test_axiom_refs_are_derived_rows(store_env: SimpleNamespace) -> None:
    rows = store_env.db_models
    with Session(store_env.db.engine) as session:
        store_env.template_store.save_pack(
            session, pack_from_dict(_raw("refs")), store_env.actor
        )
        refs = session.exec(select(rows.TemplateAxiomRefRow)).all()
    by_axiom: dict[str, set[str]] = {}
    for ref in refs:
        by_axiom.setdefault(ref.axiom_id, set()).add(ref.ref_id)
    assert by_axiom["refs-ax-invoice-refers-po"] == {
        "refs-ent-invoice",
        "refs-rel-invoice-po",
        "refs-ent-po",
    }
    assert by_axiom["refs-ax-po-not-invoice"] == {"refs-ent-po", "refs-ent-invoice"}


def test_delete_refuses_a_referenced_component_and_allows_a_free_one(
    store_env: SimpleNamespace,
) -> None:
    store, rows = store_env.template_store, store_env.db_models
    raw = _raw("del")
    raw["components"].append(
        {"id": "del-sys-crm", "pattern": "System", "key": "system:crm", "label": "CRM"}
    )
    with Session(store_env.db.engine) as session:
        store.save_pack(session, pack_from_dict(raw), store_env.actor)
        with pytest.raises(store.PackInvalid) as caught:
            store.delete_component(
                session, "del", "del-sys-erp", store_env.actor, expected_version=1
            )
        referencing = {
            i.element_id for i in caught.value.issues if i.code == "dangling_endpoint"
        }
        assert referencing == {"del-e-sys-po", "del-e-sys-pay"}
        with pytest.raises(store.PackInvalid) as caught:
            store.delete_component(
                session, "del", "del-ent-po", store_env.actor, expected_version=1
            )
        assert "axiom_dangling_ref" in {i.code for i in caught.value.issues}

        stored = store.delete_component(
            session, "del", "del-sys-crm", store_env.actor, expected_version=1
        )
        assert stored.version == 2
        assert session.get(rows.TemplateComponentRow, "del-sys-crm") is None
        assert (
            _count(
                session,
                rows.AuditEventRow,
                action="template.component_deleted",
                artefact_id="del-sys-crm",
            )
            == 1
        )


def test_dependent_pack_blocks_breaking_its_dependency(
    store_env: SimpleNamespace,
) -> None:
    store = store_env.template_store
    entities, flows = split_entities_and_flows(_raw("dep"), "dep-entities", "dep-flows")
    with Session(store_env.db.engine) as session:
        with pytest.raises(store.PackInvalid):  # dependency not stored yet
            store.save_pack(session, pack_from_dict(flows), store_env.actor)
        store.save_pack(session, pack_from_dict(entities), store_env.actor)
        store.save_pack(session, pack_from_dict(flows), store_env.actor)

        loaded, deps = store.load_with_dependencies(session, "dep-flows")
        assert [d.id for d in deps] == ["dep-entities"]
        assert len(project(loaded, deps)) > 0

        without_gr = copy.deepcopy(entities)
        without_gr["components"] = [
            c for c in without_gr["components"] if c["id"] != "dep-ent-gr"
        ]
        with pytest.raises(store.PackInvalid) as caught:
            store.save_pack(
                session, pack_from_dict(without_gr), store_env.actor, expected_version=1
            )
        assert any(
            "dependent pack 'dep-flows' would break" in i.message
            for i in caught.value.issues
        )


def test_concurrent_save_cannot_overwrite_a_newer_version(
    store_env: SimpleNamespace,
) -> None:
    """Two writers both hold version 1. The second must end StalePackVersion,
    not silently overwrite the first writer's version 2 (lost update)."""
    store = store_env.template_store
    raw = _raw("lock")
    with Session(store_env.db.engine) as session:
        store.save_pack(session, pack_from_dict(raw), store_env.actor)
    first, second = copy.deepcopy(raw), copy.deepcopy(raw)
    first["name"], second["name"] = "First writer", "Second writer"

    outcome: dict[str, object] = {}
    contender_started = threading.Event()

    def contend() -> None:
        with Session(store_env.db.engine) as contender:
            contender_started.set()
            try:
                outcome["stored"] = store.save_pack(
                    contender,
                    pack_from_dict(second),
                    store_env.actor,
                    expected_version=1,
                )
            except Exception as exc:  # recorded for the assertion below
                outcome["error"] = exc

    holder = Session(store_env.db.engine)
    try:
        store._save(
            holder, pack_from_dict(first), store_env.actor, 1
        )  # staged, row locked
        worker = threading.Thread(target=contend)
        worker.start()
        contender_started.wait(5)
        time.sleep(0.5)  # let the contender reach the pack row and wait on it
        holder.commit()
    finally:
        holder.close()
    worker.join(15)
    assert not worker.is_alive()
    assert isinstance(outcome.get("error"), store.StalePackVersion), outcome
    with Session(store_env.db.engine) as session:
        stored = store.load_pack(session, "lock")
        assert (stored.name, stored.version) == ("First writer", 2)


def test_cyclic_pack_dependencies_are_refused(store_env: SimpleNamespace) -> None:
    store = store_env.template_store
    base = {"layer": "core", "components": [], "edges": []}
    with Session(store_env.db.engine) as session:
        store.save_pack(
            session,
            pack_from_dict({**base, "id": "cyc-a", "name": "A"}),
            store_env.actor,
        )
        store.save_pack(
            session,
            pack_from_dict(
                {**base, "id": "cyc-b", "name": "B", "dependencies": ["cyc-a"]}
            ),
            store_env.actor,
        )
        with pytest.raises(store.PackInvalid) as caught:
            store.save_pack(
                session,
                pack_from_dict(
                    {**base, "id": "cyc-a", "name": "A", "dependencies": ["cyc-b"]}
                ),
                store_env.actor,
                expected_version=1,
            )
    assert ("dependency_cycle", "cyc-a") in {
        (i.code, i.element_id) for i in caught.value.issues
    }


def test_element_id_taken_by_another_pack_is_an_issue_not_a_crash(
    store_env: SimpleNamespace,
) -> None:
    store = store_env.template_store
    with Session(store_env.db.engine) as session:
        store.save_pack(session, pack_from_dict(_raw("owner")), store_env.actor)
        intruder = {
            "id": "intruder",
            "name": "Intruder",
            "layer": "core",
            "components": [
                {
                    "id": "owner-sys-erp",
                    "pattern": "System",
                    "key": "system:x",
                    "label": "X",
                }
            ],
        }
        with pytest.raises(store.PackInvalid) as caught:
            store.save_pack(session, pack_from_dict(intruder), store_env.actor)
    assert ("duplicate_id", "owner-sys-erp") in {
        (i.code, i.element_id) for i in caught.value.issues
    }


def test_imported_apqc_pack_round_trips_through_postgres(
    store_env: SimpleNamespace,
) -> None:
    from services.templates.importers.apqc import import_source, source_for

    store = store_env.template_store
    pack = import_source(source_for("generic")).pack
    with Session(store_env.db.engine) as session:
        stored = store.save_pack(session, pack, store_env.actor)
        assert stored.version == 1
    with Session(store_env.db.engine) as session:
        loaded = store.load_pack(session, "apqc-generic")
        assert content_json(loaded) == content_json(pack)
        again = store.save_pack(session, loaded, store_env.actor)
    assert again.version == 1


def test_cli_load_says_whether_it_wrote(store_env: SimpleNamespace) -> None:
    from typer.testing import CliRunner

    from services.templates.cli import app

    runner = CliRunner()
    first = runner.invoke(app, ["load", str(PACK_FILE)])
    assert first.exit_code == 0, first.output
    assert "stored at version 1" in first.output
    second = runner.invoke(app, ["load", str(PACK_FILE)])
    assert second.exit_code == 0, second.output
    assert "unchanged — identical to stored version 1" in second.output


def test_save_pack_emits_a_span_saying_whether_it_wrote(
    store_env: SimpleNamespace,
) -> None:
    from services.api.tests.template_fixtures import captured_spans, spans_named

    exporter = captured_spans()
    exporter.clear()
    store = store_env.template_store
    pack = pack_from_dict(_raw("traced"))
    with Session(store_env.db.engine) as session:
        store.save_pack(session, pack, store_env.actor)
        store.save_pack(session, pack, store_env.actor)
    first, second = spans_named(exporter, "agent.template.save_pack")
    assert (first.attributes["agent.written"], first.attributes["agent.version"]) == (
        True,
        1,
    )
    assert (second.attributes["agent.written"], second.attributes["agent.version"]) == (
        False,
        1,
    )
    assert first.attributes["tenant.id"] == "aqlaar-teleology-studio"
    assert first.attributes["agent.role"] == "template-store"
