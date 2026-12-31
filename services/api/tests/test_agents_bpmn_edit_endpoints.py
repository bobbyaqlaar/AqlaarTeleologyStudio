from __future__ import annotations

import importlib
import sys
from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient

from linear_bpmn import render_linear_bpmn_xml


def _agents_test_client() -> tuple[TestClient, object]:
    for name in [
        "auth",
        "db_models",
        "stream_ids",
        "org_themes",
        "models",
        "agent_schedule",
        "db",
        "audit",
        "bpmn_utils",
        "bpmn_edit",
        "fuseki_client",
        "fuseki_safe",
        "scope",
        "solutions_router",
        "alignment_router",
        "llm",
        "process_router",
    ]:
        sys.modules[name] = importlib.import_module(name)

    agents_router = importlib.import_module("agents_router")
    app = FastAPI()
    app.include_router(agents_router.router)
    return TestClient(app), agents_router


class _FakeResult:
    def __init__(self, rows: list[object]) -> None:
        self._rows = rows

    def all(self) -> list[object]:
        return list(self._rows)

    def first(self) -> object | None:
        return self._rows[0] if self._rows else None


class _FakeSession:
    def __init__(
        self,
        *,
        engagement: object,
        state: object,
        comments: list[object] | None = None,
        teleology_rows: list[object] | None = None,
    ) -> None:
        self.engagement = engagement
        self.state = state
        self.comments = comments or []
        self.teleology_rows = teleology_rows or []
        self.added: list[object] = []
        self.commits = 0

    def __enter__(self) -> _FakeSession:
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        return None

    def get(self, model: type[object], key: object, **_lock: object) -> object | None:
        if model.__name__ == "EngagementRow" and key == self.engagement.id:
            return self.engagement
        if model.__name__ == "ProcessStateRow" and key == (
            self.state.engagement_id,
            self.state.stream_type,
        ):
            return self.state
        return None

    def exec(self, query) -> _FakeResult:
        entity = query.column_descriptions[0]["entity"]
        if entity.__name__ == "CommentRow":
            return _FakeResult(self.comments)
        if entity.__name__ == "TeleologyRowDB":
            return _FakeResult(self.teleology_rows)
        if entity.__name__ == "ApplicationRow":
            return _FakeResult([SimpleNamespace(id="sap-erp", name="SAP S/4HANA")])
        raise AssertionError(f"Unexpected query entity: {entity}")

    def add(self, row: object) -> None:
        self.added.append(row)

    def commit(self) -> None:
        self.commits += 1

    def refresh(self, _row: object) -> None:
        return None


def _linear_state() -> object:
    return SimpleNamespace(
        engagement_id="eng-1",
        stream_type="o2c",
        bpmn_xml=render_linear_bpmn_xml(
            "o2c",
            [
                ("Task_1", "Capture order", "sales"),
                ("Task_2", "Approve order", "finance"),
            ],
            process_name="Order to Cash",
        ),
        element_meta={
            "Task_1": {"functionUnit": "sales"},
            "Task_2": {"functionUnit": "finance", "systems": ["sap-erp"]},
        },
        updated_at="2026-08-18T12:00:00Z",
    )


def _engagement() -> object:
    return SimpleNamespace(
        id="eng-1",
        industry="generic",
        participants=[
            {
                "userId": "user-consultant",
                "displayName": "Consultant",
                "role": "consultant",
            }
        ],
    )


def _bind_membership(monkeypatch, session: _FakeSession) -> None:
    """The route gate reads the same fake engagement the handler does."""
    membership = importlib.import_module("membership")

    def _assert(engagement_id: str, actor: object) -> dict:
        membership.require_member_engagement(session, engagement_id, actor)
        participants = getattr(session.engagement, "participants", [])
        return membership.participant_record(participants, getattr(actor, "id", ""))

    monkeypatch.setattr(membership, "assert_member", _assert)


def test_draft_bpmn_edits_filters_invalid_ids_and_clamps(monkeypatch) -> None:
    client, agents_router = _agents_test_client()
    session = _FakeSession(
        engagement=_engagement(),
        state=_linear_state(),
        comments=[
            SimpleNamespace(
                author_name="Jordan Lee",
                role="stakeholder",
                target_label="Approve order",
                body=" Credit review still manual. ",
            )
        ],
        teleology_rows=[
            SimpleNamespace(
                function_unit=None,
                gaps=["Manual credit review delays fulfillment"],
            )
        ],
    )

    async def fake_generate_json(system: str, user: str, schema: dict, max_tokens: int):
        assert "Approve order" in user
        assert "Manual credit review delays fulfillment" in user
        assert "Credit review still manual." in user
        return (
            {
                "proposals": [
                    {
                        "op": "rename",
                        "taskId": "Task_missing",
                        "name": "Bad rename",
                        "rationale": "hallucinated",
                    },
                    *[
                        {
                            "op": "rename",
                            "taskId": "Task_1" if idx % 2 == 0 else "Task_2",
                            "name": f"Rename step {idx}",
                            "rationale": f"reason {idx}",
                        }
                        for idx in range(11)
                    ],
                ]
            },
            "claude",
        )

    monkeypatch.setattr(agents_router, "get_session", lambda: session)
    monkeypatch.setattr(agents_router, "generate_json", fake_generate_json)
    _bind_membership(monkeypatch, session)

    response = client.post("/api/v1/agents/eng-1/o2c/draft-bpmn-edits")

    assert response.status_code == 200
    body = response.json()
    assert body["source"] == "claude"
    assert len(body["proposals"]) == 10
    assert all(item["taskId"] in {"Task_1", "Task_2"} for item in body["proposals"])
    assert session.state.element_meta == {
        "Task_1": {"functionUnit": "sales"},
        "Task_2": {"functionUnit": "finance", "systems": ["sap-erp"]},
    }
    assert [row.__class__.__name__ for row in session.added] == ["AuditEventRow"]
    assert session.commits == 1


def test_apply_bpmn_edit_updates_process_state_and_clears_meta(monkeypatch) -> None:
    client, agents_router = _agents_test_client()
    session = _FakeSession(engagement=_engagement(), state=_linear_state())
    bpmn_edit = importlib.import_module("bpmn_edit")

    monkeypatch.setattr(agents_router, "get_session", lambda: session)
    _bind_membership(monkeypatch, session)

    response = client.post(
        "/api/v1/agents/eng-1/o2c/apply-bpmn-edit",
        json={"op": "remove", "taskId": "Task_1", "rationale": "Remove manual step"},
    )

    assert response.status_code == 200
    body = response.json()
    assert [task["id"] for task in bpmn_edit.tasks_ordered(body["bpmnXml"])] == [
        "Task_2"
    ]
    assert body["elementMeta"] == {
        "Task_2": {"functionUnit": "finance", "systems": ["sap-erp"]}
    }
    assert session.state.element_meta == {
        "Task_2": {"functionUnit": "finance", "systems": ["sap-erp"]}
    }
    assert [row.__class__.__name__ for row in session.added] == [
        "SimpleNamespace",
        "AuditEventRow",
    ]
    assert session.commits == 1


def test_apply_bpmn_edit_returns_422_on_value_error(monkeypatch) -> None:
    client, agents_router = _agents_test_client()
    session = _FakeSession(
        engagement=_engagement(),
        state=SimpleNamespace(
            engagement_id="eng-1",
            stream_type="o2c",
            bpmn_xml="""<?xml version="1.0" encoding="UTF-8"?>
<bpmn:definitions xmlns:bpmn="http://www.omg.org/spec/BPMN/20100524/MODEL">
  <bpmn:process id="Process_o2c" isExecutable="false">
    <bpmn:startEvent id="StartEvent_1" name="Start" />
    <bpmn:task id="Task_1" name="Capture order" />
    <bpmn:exclusiveGateway id="Gateway_1" name="Decision" />
    <bpmn:task id="Task_2" name="Approve order" />
    <bpmn:endEvent id="EndEvent_1" name="End" />
    <bpmn:sequenceFlow id="Flow_1" sourceRef="StartEvent_1" targetRef="Task_1" />
    <bpmn:sequenceFlow id="Flow_2" sourceRef="Task_1" targetRef="Gateway_1" />
    <bpmn:sequenceFlow id="Flow_3" sourceRef="Gateway_1" targetRef="Task_2" />
    <bpmn:sequenceFlow id="Flow_4" sourceRef="Task_2" targetRef="EndEvent_1" />
  </bpmn:process>
</bpmn:definitions>
""",
            element_meta={},
            updated_at="2026-08-18T12:00:00Z",
        ),
    )

    monkeypatch.setattr(agents_router, "get_session", lambda: session)
    _bind_membership(monkeypatch, session)

    response = client.post(
        "/api/v1/agents/eng-1/o2c/apply-bpmn-edit",
        json={"op": "remove", "taskId": "Task_1", "rationale": "Need gateway path"},
    )

    assert response.status_code == 422
    assert response.json() == {
        "detail": "Non-linear BPMN requires manual structure edits"
    }
    assert session.commits == 0
