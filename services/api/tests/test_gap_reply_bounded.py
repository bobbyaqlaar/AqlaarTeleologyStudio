"""PB-131 — gap analysis must not throw the model's reply away, or hide that it did.

Measured on the route's own 140-task prompt against ``qwen3:4b``. With
``GAP_SCHEMA`` as it was, the reply ran to the 2048-token cap
(``done_reason: length``) in 288.2s and was unparseable. With ``maxItems: 6``
added, it stopped by itself after 479 tokens and 89.6s and parsed into 6
suggestions. The prompt always said "at most 6"; the schema did not, so
constrained decoding never stopped the model.

These tests hold four things:

- the bound is in the schema, read from the same constant the prompt states;
- the caller enforces it, because OpenRouter gets the schema only as prose
  and Claude gets it only as a description;
- the Claude fallback receives a schema Anthropic structured outputs accept;
- a failure is logged, and ``source`` names who answered.

The model is stubbed at ``gaps_router.generate_json`` for the route tests and
at the SDK seam for the fallback test. Nothing here contacts a model.
"""

from __future__ import annotations

import asyncio
import copy
import logging
import types

import anthropic
import pytest

import gaps_router
import llm
from llm import LlmUnavailable

STREAM = "custom-gap-check"


def _suggestion(i: int) -> dict:
    return {
        "severity": "info",
        "elementId": None,
        "elementLabel": None,
        "message": f"model suggestion {i}",
    }


def _client():
    from fastapi.testclient import TestClient

    from main import app

    return TestClient(app)


def _engagement_with_custom_stream(client, headers: dict) -> str:
    created = client.post(
        "/api/v1/engagements",
        json={"name": "PB-131", "client": "Zeta", "industry": "generic"},
        headers=headers,
    )
    assert created.status_code == 200, created.text
    eng = created.json()
    cfg = client.patch(
        f"/api/v1/engagements/{eng['id']}/config",
        json={
            "industry": "generic",
            "enterpriseFunctions": eng["enterpriseFunctions"],
            "valueStreams": [
                {
                    "type": STREAM,
                    "label": "Gap Check",
                    "enabled": True,
                    "origin": "custom",
                    "sourceIndustry": None,
                }
            ],
            "autoLoadTemplates": True,
        },
        headers=headers,
    )
    assert cfg.status_code == 200, cfg.text
    state = client.get(f"/api/v1/process/{eng['id']}/{STREAM}", headers=headers)
    assert state.status_code == 200, state.text
    return eng["id"]


def _analyze(monkeypatch: pytest.MonkeyPatch, answer) -> tuple[dict, str]:
    """POST analyze with the model replaced by ``answer``: (body, engagement)."""
    monkeypatch.setattr("gaps_router.generate_json", answer)
    client = _client()
    headers = {"X-OTS-Role": "consultant"}
    eng_id = _engagement_with_custom_stream(client, headers)
    response = client.post(f"/api/v1/gaps/{eng_id}/{STREAM}/analyze", headers=headers)
    assert response.status_code == 200, response.text
    return response.json(), eng_id


def _keys(node: object) -> set[str]:
    """Every key used anywhere in a JSON Schema (not the text of its values)."""
    if isinstance(node, list):
        return set().union(*(_keys(item) for item in node)) if node else set()
    if isinstance(node, dict):
        return set(node).union(*(_keys(value) for value in node.values()))
    return set()


def _from_model(body: dict) -> list[dict]:
    return [s for s in body["suggestions"] if s["id"].startswith("gap-llm-")]


def test_the_schema_carries_the_bound_the_prompt_states() -> None:
    bound = gaps_router.MAX_GAP_SUGGESTIONS
    assert gaps_router.GAP_SCHEMA["properties"]["suggestions"]["maxItems"] == bound, (
        "without maxItems, constrained decoding lets the model write to the "
        "token cap and the truncated reply is discarded (PB-131)"
    )
    assert f"at most {bound} suggestions" in gaps_router.SYSTEM_PROMPT, (
        "the prompt and the schema state different bounds"
    )


def test_an_overlong_reply_is_cut_to_the_bound(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """OpenRouter enforces no schema, so the route must."""

    async def _nine(*_args: object, **_kwargs: object) -> tuple[dict, str]:
        return {"suggestions": [_suggestion(i) for i in range(9)]}, "openrouter"

    body, _ = _analyze(monkeypatch, _nine)

    assert [s["message"] for s in _from_model(body)] == [
        f"model suggestion {i}" for i in range(gaps_router.MAX_GAP_SUGGESTIONS)
    ]


@pytest.mark.parametrize(
    ("provider", "label"),
    [
        ("openrouter", "heuristic+llm"),
        ("claude", "heuristic+llm(claude)"),
        ("ollama", "heuristic+ollama"),
    ],
)
def test_the_source_names_the_model_that_answered(
    monkeypatch: pytest.MonkeyPatch, provider: str, label: str
) -> None:
    async def _one(*_args: object, **_kwargs: object) -> tuple[dict, str]:
        return {"suggestions": [_suggestion(0)]}, provider

    body, _ = _analyze(monkeypatch, _one)

    assert body["source"] == label, f"a {provider} answer was labelled {body['source']}"
    assert [s["message"] for s in _from_model(body)] == ["model suggestion 0"]


def test_an_empty_answer_is_still_the_models_answer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """``heuristic`` must mean the model produced nothing usable, not "it said none"."""

    async def _none(*_args: object, **_kwargs: object) -> tuple[dict, str]:
        return {"suggestions": []}, "ollama"

    body, _ = _analyze(monkeypatch, _none)

    assert body["source"] == "heuristic+ollama"
    assert _from_model(body) == []


def test_a_failed_model_call_is_logged_and_labelled_heuristic(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    cause = "qwen3:4b at http://daemon: Unterminated string starting at char 8958"

    async def _truncated(*_args: object, **_kwargs: object) -> tuple[dict, str]:
        raise LlmUnavailable(cause)

    with caplog.at_level(logging.WARNING, logger="gaps_router"):
        body, eng_id = _analyze(monkeypatch, _truncated)

    assert body["source"] == "heuristic"
    assert _from_model(body) == []
    assert body["suggestions"], "the heuristic suggestions were lost too"
    logged = [r.getMessage() for r in caplog.records if r.levelno == logging.WARNING]
    assert any(
        cause in line and eng_id in line and STREAM in line for line in logged
    ), f"the failure left no warning naming its cause and stream: {logged}"


def test_the_claude_fallback_receives_a_schema_it_accepts(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Anthropic structured outputs reject array-length constraints.

    The bound goes into ``description`` instead, and everything else reaches
    Claude as it did before: in particular a ``["string", "null"]`` type list,
    which ``anthropic.transform_schema`` would have raised on. The caller's
    schema must come through unchanged, because ollama needs the real bound.
    """
    monkeypatch.setenv("OTS_LLM_PROVIDER", "hosted")
    sent: dict = {}
    original = copy.deepcopy(gaps_router.GAP_SCHEMA)

    async def _openrouter_down(*_args: object, **_kwargs: object) -> dict:
        raise RuntimeError("OpenRouter down")

    class _AsyncSdk:
        def __init__(self, *args: object, **kwargs: object) -> None:
            self.messages = self

        async def __aenter__(self) -> "_AsyncSdk":
            return self

        async def __aexit__(self, *args: object) -> None:
            return None

        async def create(self, **kwargs: object) -> types.SimpleNamespace:
            sent.update(kwargs)
            text = types.SimpleNamespace(type="text", text='{"suggestions": []}')
            return types.SimpleNamespace(stop_reason="end_turn", content=[text])

    monkeypatch.setattr(llm, "_openrouter_json", _openrouter_down)
    monkeypatch.setattr(anthropic, "AsyncAnthropic", _AsyncSdk)

    payload, source = asyncio.run(
        llm.generate_json("s", "u", gaps_router.GAP_SCHEMA, max_tokens=64)
    )

    assert (payload, source) == ({"suggestions": []}, "claude")
    schema = sent["output_config"]["format"]["schema"]
    suggestions = schema["properties"]["suggestions"]
    assert "maxItems" not in _keys(schema), (
        "an array-length constraint reached Anthropic structured outputs"
    )
    assert "maxItems" in suggestions.get("description", ""), (
        "the bound was dropped instead of carried as a description"
    )
    assert suggestions["items"]["properties"]["elementId"]["type"] == [
        "string",
        "null",
    ], "a nullable field no longer reaches Claude as it did before PB-131"
    assert gaps_router.GAP_SCHEMA == original, "the caller's schema was mutated"


def test_a_field_named_like_a_keyword_is_left_alone() -> None:
    """Inside ``properties`` the keys are field names, not schema keywords."""
    schema = {
        "type": "object",
        "properties": {
            "maxItems": {"type": "integer"},
            "tags": {"type": "array", "items": {"type": "string"}, "maxItems": 3},
        },
        "required": ["maxItems", "tags"],
        "additionalProperties": False,
    }

    sent = llm._length_bounds_as_descriptions(schema)

    assert sent["properties"]["maxItems"] == {"type": "integer"}, (
        "a field called maxItems was treated as a keyword and removed"
    )
    assert "maxItems" not in sent["properties"]["tags"]
    assert sent["properties"]["tags"]["description"] == "{maxItems: 3}"


def test_startup_does_not_silence_the_api_loggers() -> None:
    """Alembic's ``fileConfig`` disabled every existing logger by default.

    ``main.lifespan`` runs ``init_db()``, which runs alembic, whose
    ``migrations/env.py`` called ``fileConfig`` with
    ``disable_existing_loggers=True``. Measured: 40 loggers disabled after
    startup, these two among them, so the warnings above would never reach an
    operator on a running API.
    """
    from db import init_db

    init_db()

    for name in ("gaps_router", "agents_router"):
        assert not logging.getLogger(name).disabled, (
            f"{name}'s logger is disabled after startup: its warnings are silent"
        )
