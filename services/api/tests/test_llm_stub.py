"""PB-129 — the stub model answers every drafting agent usefully, or says why not.

A schema-valid answer is not enough for an e2e run. Four of the seven routes
match the reply to ids from their own prompt and drop the rest, so a fixed
answer would draft nothing and the screen would say "0" for the wrong reason.
These tests therefore go through the real routes, on a real two-stream
engagement, with only the provider switched: the prompt the stub reads is the
prompt the route builds, so a reworded prompt fails here.

Needs Postgres and Fuseki, like the other DB-backed modules. No model is
contacted: both hosted calls and the ollama call are replaced by failures.
"""

from __future__ import annotations

import asyncio
import copy
from collections.abc import Iterator
from pathlib import Path

import pytest

import agents_router
import gaps_router
import llm
import llm_stub

HEADERS = {"X-OTS-Role": "consultant"}
BASELINES = Path(__file__).resolve().parents[3] / "data" / "baselines"
MARK = "[stub]"


def _violations(value: object, schema: dict, at: str = "$") -> list[str]:
    """Where ``value`` breaks ``schema``; covers the keywords this API uses.

    ``jsonschema`` is not a dependency of this repository, and an unknown
    keyword is an error rather than a silent pass.
    """
    known = {
        "type",
        "properties",
        "required",
        "additionalProperties",
        "items",
        "enum",
        "maxItems",
    }
    assert set(schema) <= known, f"{at}: the checker does not know {set(schema)}"
    kinds = schema.get("type", [])
    kinds = kinds if isinstance(kinds, list) else [kinds]
    python = {"object": dict, "array": list, "string": str, "null": type(None)}
    if kinds and not any(isinstance(value, python[kind]) for kind in kinds):
        return [f"{at}: {value!r} is not {kinds}"]
    found: list[str] = []
    if "enum" in schema and value not in schema["enum"]:
        found.append(f"{at}: {value!r} is not in the enum")
    if isinstance(value, dict):
        properties = schema.get("properties", {})
        found += [f"{at}: {k} missing" for k in schema["required"] if k not in value]
        found += [f"{at}: {k} not allowed" for k in value if k not in properties]
        for key, sub in properties.items():
            if key in value:
                found += _violations(value[key], sub, f"{at}.{key}")
    if isinstance(value, list):
        if len(value) > schema.get("maxItems", len(value)):
            found.append(f"{at}: {len(value)} items")
        for index, item in enumerate(value):
            found += _violations(item, schema["items"], f"{at}[{index}]")
    return found


def test_the_schema_checker_can_fail() -> None:
    schema = gaps_router.GAP_SCHEMA
    good = {
        "severity": "info",
        "elementId": None,
        "elementLabel": None,
        "message": "m",
    }
    assert _violations({"suggestions": [good]}, schema) == []
    for bad in (
        {},
        {"suggestions": [{**good, "severity": "loud"}]},
        {"suggestions": [{**good, "extra": 1}]},
        {"suggestions": [{**good, "message": None}]},
        {"suggestions": [good] * 7},
    ):
        assert _violations(bad, schema), f"accepted {bad}"


@pytest.fixture(autouse=True)
def _stub_provider(monkeypatch: pytest.MonkeyPatch) -> Iterator[list[dict]]:
    """Select the stub, and make every real model path an error.

    Also checks each reply against the schema its caller sent. Yields the
    replies, so a test can prove the stub was reached at all.
    """
    monkeypatch.setenv("OTS_LLM_PROVIDER", "stub")
    monkeypatch.setenv("ENVIRONMENT", "testing")

    async def _forbidden(*_args: object, **_kwargs: object) -> dict:
        raise AssertionError("a real model was called under the stub")

    for name in ("_ollama_json", "_openrouter_json", "_claude_json"):
        monkeypatch.setattr(llm, name, _forbidden)

    replies: list[dict] = []
    real = llm_stub.answer

    def _checked(system: str, user: str, schema: dict) -> dict:
        reply = real(system, user, schema)
        assert _violations(reply, schema) == []
        assert real(system, user, schema) == reply, "the stub is not deterministic"
        replies.append(copy.deepcopy(reply))
        return reply

    monkeypatch.setattr(llm_stub, "answer", _checked)
    yield replies


@pytest.fixture(scope="module")
def client():
    from fastapi.testclient import TestClient

    from main import app

    return TestClient(app)


@pytest.fixture(scope="module")
def engagement(client) -> Iterator[str]:
    """Telecom, as the e2e journey creates it, with one objective on O2C."""
    created = client.post(
        "/api/v1/engagements",
        json={"name": "PB-129 stub", "client": "Zeta", "industry": "telecom"},
        headers=HEADERS,
    )
    assert created.status_code == 200, created.text
    eng_id = created.json()["id"]
    rows = client.get(f"/api/v1/teleology/{eng_id}", headers=HEADERS)
    assert rows.status_code == 200, rows.text
    row = next(
        r
        for r in rows.json()["rows"]
        if r["streamType"] == "o2c" and not r.get("functionUnit")
    )
    goal = client.patch(
        f"/api/v1/teleology/{eng_id}/rows/{row['id']}",
        json={"goals": ["Cut order cycle time by 30%"]},
        headers=HEADERS,
    )
    assert goal.status_code == 200, goal.text
    # The map and the graph are both created by the first visit to their page.
    for stream in ("o2c", "p2p"):
        opened = client.get(f"/api/v1/process/{eng_id}/{stream}", headers=HEADERS)
        assert opened.status_code == 200, opened.text
    graph = client.post(f"/api/v1/ontology/{eng_id}/o2c/initialize", headers=HEADERS)
    assert graph.status_code == 200, graph.text
    yield eng_id
    client.delete(f"/api/v1/engagements/{eng_id}", headers=HEADERS)


def _tasks(eng_id: str, stream: str) -> dict[str, str]:
    from bpmn_utils import extract_tasks
    from db import get_session
    from db_models import ProcessStateRow

    with get_session() as session:
        state = session.get(ProcessStateRow, (eng_id, stream))
        if state is None:  # A loaded stream whose map nobody has opened.
            return {}
        return {t["id"]: t["name"] for t in extract_tasks(state.bpmn_xml)}


def _post(client, path: str) -> dict:
    response = client.post(path, headers=HEADERS)
    assert response.status_code == 200, response.text
    return response.json()


def test_tags_are_proposed_for_every_untagged_step(
    client, engagement: str, _stub_provider: list[dict]
) -> None:
    body = _post(client, f"/api/v1/agents/{engagement}/p2p/draft-process-tags")
    from db import get_session
    from db_models import ProcessStateRow

    with get_session() as session:
        meta = session.get(ProcessStateRow, (engagement, "p2p")).element_meta or {}
    untagged = {t for t in _tasks(engagement, "p2p") if not meta[t].get("functionUnit")}
    assert body["source"] == "stub"
    assert untagged, "the fixture has nothing to tag, so this proves nothing"
    assert {s["taskId"] for s in body["suggestions"]} == untagged
    assert all(s["systems"] for s in body["suggestions"])
    assert len(_stub_provider) == 1


def test_gap_analysis_points_at_a_real_step(client, engagement: str) -> None:
    body = _post(client, f"/api/v1/gaps/{engagement}/o2c/analyze")
    drafted = [s for s in body["suggestions"] if s["id"].startswith("gap-llm-")]
    assert body["source"] == "heuristic+stub"
    tasks = _tasks(engagement, "o2c")
    pointed = [s for s in drafted if s["elementId"]]
    assert pointed, drafted
    assert all(tasks[s["elementId"]] == s["elementLabel"] for s in pointed)
    assert all(s["message"].startswith(MARK) for s in drafted)


def test_ontology_links_survive_the_routes_own_filter(client, engagement: str) -> None:
    body = _post(client, f"/api/v1/agents/{engagement}/o2c/draft-ontology-links")
    assert body["source"] == "stub"
    assert body["conceptMappings"], "no candidate concept was proposed"
    for item in body["conceptMappings"]:
        assert item["conceptLabel"] and item["rationale"].startswith(MARK)


def test_bpmn_edits_are_applicable(client, engagement: str) -> None:
    body = _post(client, f"/api/v1/agents/{engagement}/o2c/draft-bpmn-edits")
    tasks = _tasks(engagement, "o2c")
    assert body["source"] == "stub"
    # Both, by name: the route drops a proposal it cannot place, and an "add"
    # alone would still change the map.
    assert [proposal["op"] for proposal in body["proposals"]] == ["rename", "add"]
    assert all(proposal["name"].startswith(MARK) for proposal in body["proposals"])
    for proposal in body["proposals"]:
        applied = client.post(
            f"/api/v1/agents/{engagement}/o2c/apply-bpmn-edit",
            json=proposal,
            headers=HEADERS,
        )
        assert applied.status_code == 200, (proposal, applied.text)
    assert _tasks(engagement, "o2c") != tasks, "no proposal changed the map"


def test_solution_options_quote_only_real_steps(client, engagement: str) -> None:
    body = _post(client, f"/api/v1/agents/{engagement}/o2c/bridge-gaps")
    assert body["source"] == "stub"
    assert {o["optionType"] for o in body["options"]} == {
        "quick_win",
        "strategic",
        "transformational",
    }
    names = set(_tasks(engagement, "o2c").values())
    for option in body["options"]:
        assert option["title"].startswith(MARK)
        assert option["proposedChanges"]
        quoted = {step["name"] for step in option["impactedSteps"]}
        assert quoted and quoted <= names, quoted - names


def test_initiatives_span_the_loaded_streams(client, engagement: str) -> None:
    body = _post(client, f"/api/v1/agents/{engagement}/draft-initiatives")
    assert body["source"] == "heuristic+stub"
    drafted = [i for i in body["initiatives"] if i["source"] == "stub"]
    assert drafted, "every stub initiative was dropped by the route"
    for item in drafted:
        assert len(item["streams"]) >= 2
        assert item["name"].startswith(MARK)
        for link in item["streamLinks"]:
            names = set(_tasks(engagement, link["streamType"]).values())
            assert set(link["stepNames"]) <= names
    assert any(link["stepNames"] for i in drafted for link in i["streamLinks"])


def test_a_teleology_draft_covers_the_stream_and_each_unit(
    client, engagement: str
) -> None:
    for task_id, unit in zip(_tasks(engagement, "p2p"), ("sales", "finance")):
        tagged = client.patch(
            f"/api/v1/process/{engagement}/p2p/elements/{task_id}",
            json={"functionUnit": unit},
            headers=HEADERS,
        )
        assert tagged.status_code == 200, tagged.text
    body = _post(client, f"/api/v1/agents/{engagement}/p2p/draft-teleology")
    assert body["source"] == "stub"
    assert [row["functionUnit"] for row in body["rows"]] == [None, "finance", "sales"]

    # What the screen reloads after the click, not only what the reply claims.
    matrix = client.get(f"/api/v1/teleology/{engagement}", headers=HEADERS).json()
    drafted = {r["functionUnit"]: r for r in matrix["rows"] if r["streamType"] == "p2p"}
    assert set(drafted) == {None, "finance", "sales"}
    for row in drafted.values():
        assert row["approvalStatus"] == "draft"
        for written in ("goals", "gaps", "ambitions"):
            assert row[written], written
            assert all(text.startswith(MARK) for text in row[written])


def _stream_row(client, eng_id: str, stream: str) -> dict:
    matrix = client.get(f"/api/v1/teleology/{eng_id}", headers=HEADERS).json()
    return next(
        row
        for row in matrix["rows"]
        if row["streamType"] == stream and not row["functionUnit"]
    )


def test_a_draft_goes_beside_the_objectives_already_measured(
    client, engagement: str
) -> None:
    """PB-143, the owner's decision: nothing a consultant measured is touched."""
    measured = {
        "id": "obj-cycle",
        "statement": "Cut invoice cycle time",
        "kpi": "calendar days",
        "currentValue": "12",
        "targetValue": "5",
        "horizon": "Q2",
        "ownerFunctionId": "finance",
    }
    row = _stream_row(client, engagement, "p2p")
    saved = client.patch(
        f"/api/v1/teleology/{engagement}/rows/{row['id']}",
        json={"objectives": [measured]},
        headers=HEADERS,
    )
    assert saved.status_code == 200, saved.text

    _post(client, f"/api/v1/agents/{engagement}/p2p/draft-teleology")
    after = _stream_row(client, engagement, "p2p")
    assert after["objectives"][0] == measured
    drafted = after["objectives"][1:]
    assert len(drafted) == 2
    for objective in drafted:
        assert objective["statement"].startswith(MARK)
        # The agent proposes an outcome; it does not make up a measure for it.
        assert {v for k, v in objective.items() if k not in ("id", "statement")} == {
            None
        }
    assert len({objective["id"] for objective in after["objectives"]}) == 3
    # The score, the PDF and the other agents read goals; the screen, objectives.
    assert after["goals"] == [o["statement"] for o in after["objectives"]]

    _post(client, f"/api/v1/agents/{engagement}/p2p/draft-teleology")
    again = _stream_row(client, engagement, "p2p")
    assert again["objectives"] == after["objectives"], "the same draft was added twice"


def test_a_draft_keeps_goals_that_were_never_measured(client, engagement: str) -> None:
    """The o2c row holds a goal and no objective, as rows did before PB-090."""
    before = _stream_row(client, engagement, "o2c")["goals"]
    assert before == ["Cut order cycle time by 30%"]
    _post(client, f"/api/v1/agents/{engagement}/o2c/draft-teleology")
    after = _stream_row(client, engagement, "o2c")
    assert after["goals"][:1] == before
    assert len(after["goals"]) == 3
    assert after["goals"] == [o["statement"] for o in after["objectives"]]


def test_a_draft_goes_beside_typed_gaps_ambitions_and_themes(
    client, engagement: str
) -> None:
    """PB-146, the owner's decision: the rest of the row follows PB-143's rule."""
    typed = {
        "gaps": ["No owner for returns"],
        "ambitions": ["Accepted solution title", "Touchless billing"],
        "orgAmbitions": {"cost": ["Fewer credit notes"]},
    }
    row = _stream_row(client, engagement, "p2p")
    saved = client.patch(
        f"/api/v1/teleology/{engagement}/rows/{row['id']}", json=typed, headers=HEADERS
    )
    assert saved.status_code == 200, saved.text

    _post(client, f"/api/v1/agents/{engagement}/p2p/draft-teleology")
    after = _stream_row(client, engagement, "p2p")
    for field in ("gaps", "ambitions"):
        assert after[field][:-1] == typed[field]
        assert after[field][-1].startswith(MARK)
    themes = after["orgAmbitions"]
    assert themes["cost"][:-1] == typed["orgAmbitions"]["cost"]
    assert set(themes) == {"revenue", "cost", "cx", "ttm"}
    for drafted in themes.values():
        assert drafted[-1].startswith(MARK)

    _post(client, f"/api/v1/agents/{engagement}/p2p/draft-teleology")
    again = _stream_row(client, engagement, "p2p")
    for field in typed:
        assert again[field] == after[field], "the same draft was added twice"


def test_a_stakeholder_cannot_draft_a_teleology(
    client, engagement: str, _stub_provider: list[dict]
) -> None:
    """403 for a participant, so the role check answered, not membership."""
    added = client.post(
        f"/api/v1/engagements/{engagement}/participants",
        json={
            "userId": "user-stakeholder",
            "displayName": "S",
            "role": "stakeholder",
            "functionUnits": ["sales"],
        },
        headers=HEADERS,
    )
    assert added.status_code == 200, added.text
    refused = client.post(
        f"/api/v1/agents/{engagement}/p2p/draft-teleology",
        headers={"X-OTS-User-Role": "stakeholder"},
    )
    assert refused.status_code == 403, refused.text
    assert _stub_provider == []


# --- what it refuses ---------------------------------------------------------

SCHEMAS = {
    "teleology": agents_router.DRAFT_SCHEMA,
    "options": agents_router.OPTIONS_SCHEMA,
    "initiatives": agents_router.INITIATIVES_SCHEMA,
    "tags": agents_router.TAGS_SCHEMA,
    "links": agents_router.LINKS_SCHEMA,
    "edits": agents_router.BPMN_EDITS_SCHEMA,
    "gaps": gaps_router.GAP_SCHEMA,
}


@pytest.mark.parametrize("name", sorted(SCHEMAS))
def test_a_prompt_it_cannot_read_is_an_error_not_an_empty_list(name: str) -> None:
    """If a route's prompt is reworded, the failure must name the stub."""
    with pytest.raises(llm.LlmUnavailable, match="stub model: .*prompt"):
        asyncio.run(llm.generate_json("s", "a reworded prompt", SCHEMAS[name]))


def test_an_unknown_schema_is_refused() -> None:
    schema = {
        "type": "object",
        "properties": {"ok": {"type": "string"}},
        "required": ["ok"],
        "additionalProperties": False,
    }
    with pytest.raises(llm.LlmUnavailable, match="no drafting agent asks for ok"):
        asyncio.run(llm.generate_json("s", "u", schema))


def test_links_with_nothing_left_to_link_are_empty_not_an_error() -> None:
    """The prompt says so itself: a class list, no unlinked step, no candidate."""
    prompt = "\n".join(
        [
            "Industry: telecom · Value stream: O2C",
            "",
            "OWL classes (uri · label · linked steps · mapped concepts):",
            "- http://x/a · Order · linked=['Task_1'] · mapped=yes",
            "",
            "Unlinked BPMN steps (taskId · name):",
            "",
        ]
    )
    payload, source = asyncio.run(
        llm.generate_json("s", prompt, agents_router.LINKS_SCHEMA)
    )
    assert (payload, source) == ({"bpmnLinks": [], "conceptMappings": []}, "stub")


def test_an_unlinked_step_is_linked_to_the_class_with_its_name() -> None:
    prompt = "\n".join(
        [
            "OWL classes (uri · label · linked steps · mapped concepts):",
            "- http://x/a · Order · linked=none · mapped=yes",
            "- http://x/b · Bill customer · linked=none · mapped=yes",
            "",
            "Unlinked BPMN steps (taskId · name):",
            "- Task_9 · Bill customer",
            "",
        ]
    )
    payload, _ = asyncio.run(llm.generate_json("s", prompt, agents_router.LINKS_SCHEMA))
    assert [(x["classUri"], x["taskId"]) for x in payload["bpmnLinks"]] == [
        ("http://x/b", "Task_9")
    ]


def test_no_shipped_step_name_is_cut_in_two_at_its_comma() -> None:
    """The prompt joins names with ", ", and 76 shipped names contain one.

    Every baseline, in the prompt's own pieces of 20: each name the stub quotes
    must be a name the map has. The first piece, the one the prompt sends for a
    whole stream, must also yield at least one.
    """
    from bpmn_utils import extract_tasks

    files = sorted(BASELINES.glob("*/*.bpmn"))
    assert len(files) >= 60, f"the sweep read only {len(files)} baselines"
    split_names = 0
    for path in files:
        names = [t["name"] for t in extract_tasks(path.read_text())]
        split_names += sum(", " in name for name in names)
        for start in range(0, len(names), 20):
            piece = names[start : start + 20]
            quoted = llm_stub._exact_steps(f"  steps: {', '.join(piece)}")
            where = f"{path.parent.name}/{path.name} from {start}"
            assert set(quoted) <= set(piece), (where, set(quoted) - set(piece))
            assert quoted or start, f"{where}: no step could be quoted"
    assert split_names > 50, f"only {split_names} names hold a comma"


def test_the_industry_agent_keeps_its_own_draft_under_the_stub() -> None:
    """The eighth caller. It is not served, and it degrades as it always has."""
    from services.ingest.industry_agent import refine

    draft = {"o2c": {"label": "Order to Cash", "subtrees": []}}
    assert refine.refine_streams_sync(draft, [("1.0", "Vision")]) is draft
