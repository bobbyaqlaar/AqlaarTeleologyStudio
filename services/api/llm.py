"""Shared LLM JSON generation: a local model, a stub, or the hosted chain.

OTS_LLM_PROVIDER picks one, and it is the only switch (PB-124):

- ``ollama``  — the local daemon, and NOTHING else. A failure raises
  LlmUnavailable rather than falling back, because a fallback would put a run
  that is meant to be local back on a billed, closed-weights call whenever the
  daemon was slow or stopped. The API suite sets this: conftest.py and
  ci-python-fastapi.yml.
- ``stub``    — llm_stub.py's deterministic answers, no model and no fallback,
  for the e2e suite: playwright.config.ts's two API webServers (PB-129).
  Refused unless ENVIRONMENT is a named dev profile, at startup and per call.
- unset, empty or ``hosted`` — the hosted chain, unchanged. OpenRouter
  (OTS_LLM_MODEL / legacy OTS_GAP_FALLBACK_MODEL) is tried first with
  prompt-enforced JSON and lenient parsing. Any failure retries once through
  Anthropic claude-opus-4-8 (OTS_LLM_FALLBACK_MODEL / OTS_GAP_MODEL) with
  adaptive thinking + JSON-schema output when credentials work.
- anything else — refused. It used to mean the hosted chain, so a typo in a
  test's provider was a billed call (PB-129).

Raises LlmUnavailable when the selected path fails, so callers can surface it.
"""

from __future__ import annotations

import importlib
import json
import logging
import os
from types import ModuleType

import httpx

OPENROUTER_MODEL = (
    os.getenv("OTS_LLM_MODEL")
    or os.getenv("OTS_GAP_FALLBACK_MODEL")
    or "openrouter/auto"
)
CLAUDE_MODEL = (
    os.getenv("OTS_LLM_FALLBACK_MODEL")
    or os.getenv("OTS_GAP_MODEL")
    or "claude-opus-4-8"
)
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

# A model id is not an endpoint, so it is not in apps/web/config/endpoints.json
# (that file says so itself). Same shape as OPENROUTER_MODEL above.
OLLAMA_MODEL = os.getenv("OTS_OLLAMA_MODEL") or "qwen3:4b"


logger = logging.getLogger(__name__)


class LlmUnavailable(Exception):
    """The selected provider produced no result."""


class ProviderRefused(LlmUnavailable):
    """OTS_LLM_PROVIDER is misspelled, or names the stub outside a dev profile."""


PROVIDERS = ("hosted", "ollama", "stub")


def _sibling(name: str) -> ModuleType:
    """Another module of this directory, under whichever name this one has.

    This module loads as ``llm`` when uvicorn runs with ``--app-dir
    services/api``, and as ``services.api.llm`` from
    services/ingest/industry_agent/refine.py, where services/api is NOT on
    sys.path. A module-level ``from endpoints import ...``, the shape
    fuseki_client.py and credentials.py use, would break that second import.
    """
    return importlib.import_module(f"{__package__}.{name}" if __package__ else name)


def provider() -> str:
    """One of PROVIDERS, or ProviderRefused. Read here, nowhere else."""
    selected = os.getenv("OTS_LLM_PROVIDER") or "hosted"
    if selected not in PROVIDERS:
        raise ProviderRefused(
            f"OTS_LLM_PROVIDER={selected!r} is not one of {', '.join(PROVIDERS)}"
        )
    if selected == "stub":
        refusal = _sibling("auth").outside_dev_profile()
        if refusal:
            raise ProviderRefused(f"OTS_LLM_PROVIDER=stub {refusal}")
    return selected


def _ollama_base() -> str:
    """The daemon's URL: env var, then the config file, then an error (PB-118)."""
    return _sibling("endpoints").endpoint_from_env_or(
        "OTS_OLLAMA_URL", "services.ollama.url"
    )


async def _ollama_json(system: str, user: str, schema: dict, max_tokens: int) -> dict:
    """One non-streamed reply, decoded under the schema by the daemon itself.

    Ollama's ``format`` takes a JSON Schema and constrains decoding to it, so
    validity is the runtime's job rather than the model's good intentions. No
    credential is sent: the daemon does not take one.
    """
    base = _ollama_base().rstrip("/")
    async with httpx.AsyncClient(timeout=600) as http:
        response = await http.post(
            f"{base}/api/chat",
            json={
                "model": OLLAMA_MODEL,
                "stream": False,
                "format": schema,
                "think": False,
                "options": {"num_predict": max_tokens, "temperature": 0},
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
            },
        )
    response.raise_for_status()
    content = response.json().get("message", {}).get("content")
    if not isinstance(content, str) or not content.strip():
        raise ValueError(f"{OLLAMA_MODEL} returned no message content")
    return json.loads(content)


async def _stub_json(system: str, user: str, schema: dict, max_tokens: int) -> dict:
    """llm_stub's answer. ``max_tokens`` bounds a decoder, and there is none."""
    del max_tokens
    return _sibling("llm_stub").answer(system, user, schema)


_LENGTH_BOUNDS = ("maxItems", "minItems", "maxLength", "minLength")


def _length_bounds_as_descriptions(node: object) -> object:
    """A copy of a JSON Schema with length bounds moved into ``description``.

    PB-131: Anthropic structured outputs do not accept array- or string-length
    constraints, and gap analysis and initiative drafting now send ``maxItems``
    (ollama needs it, or the reply runs to the token cap). The caller's schema
    is not touched, and callers enforce the bound themselves.

    Not ``anthropic.transform_schema``, which does this too: it raises on
    ``"type": ["string", "null"]``, which five of this API's schemas use, so it
    would turn those routes' Claude fallback into LlmUnavailable. The
    description format is the SDK's own (``{maxItems: 6}``).
    """
    if isinstance(node, list):
        return [_length_bounds_as_descriptions(item) for item in node]
    if not isinstance(node, dict):
        return node
    copied: dict = {}
    for key, value in node.items():
        if key == "properties" and isinstance(value, dict):
            # A map of field names to schemas: a field may be CALLED maxItems.
            copied[key] = {
                name: _length_bounds_as_descriptions(sub) for name, sub in value.items()
            }
        else:
            copied[key] = _length_bounds_as_descriptions(value)
    moved = [f"{{{key}: {copied.pop(key)}}}" for key in _LENGTH_BOUNDS if key in copied]
    if moved:
        notes = "\n\n".join(moved)
        description = copied.get("description")
        copied["description"] = f"{description}\n\n{notes}" if description else notes
    return copied


async def _claude_json(system: str, user: str, schema: dict, max_tokens: int) -> dict:
    """The SDK's async client, so the call awaits instead of holding the loop.

    PB-130: this used the synchronous client inline, and every request on the
    worker stopped for the whole call (measured: a 50 ms ticker ran 0 times in
    a 2.0s call). Not ``asyncio.to_thread`` either: that holds a thread of the
    default executor, the pool every ``to_thread`` DB read in the API shares.

    One client per call, closed by ``async with``, and deliberately not cached:
    services/ingest/industry_agent/refine.py runs ``asyncio.run`` once per
    proposal, and a cached client would keep a pool bound to a closed loop.
    Missing credentials raise from the SDK and become LlmUnavailable upstream.
    """
    import anthropic

    async with anthropic.AsyncAnthropic() as client:
        response = await client.messages.create(
            model=CLAUDE_MODEL,
            max_tokens=max_tokens,
            thinking={"type": "adaptive"},
            system=system,
            output_config={
                "format": {
                    "type": "json_schema",
                    "schema": _length_bounds_as_descriptions(schema),
                }
            },
            messages=[{"role": "user", "content": user}],
        )
    if response.stop_reason == "refusal":
        raise RuntimeError("Claude refused the request")
    text = next((b.text for b in response.content if b.type == "text"), "{}")
    return json.loads(text)


async def _openrouter_json(
    system: str, user: str, schema: dict, max_tokens: int
) -> dict:
    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key:
        raise RuntimeError("OpenRouter credentials unavailable")
    system_prompt = (
        system + "\n\nRespond with ONLY a JSON object matching this schema, no prose, "
        "no markdown fences:\n" + json.dumps(schema)
    )
    async with httpx.AsyncClient(timeout=120) as http:
        response = await http.post(
            OPENROUTER_URL,
            headers={
                "Authorization": f"Bearer {api_key}",
                "X-Title": "OTS Drafting Agent",
            },
            json={
                "model": OPENROUTER_MODEL,
                "max_tokens": max_tokens,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user},
                ],
            },
        )
    response.raise_for_status()
    text = response.json()["choices"][0]["message"]["content"]
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end <= start:
        raise ValueError("No JSON object in OpenRouter reply")
    return json.loads(text[start : end + 1])


async def generate_json(
    system: str, user: str, schema: dict, max_tokens: int = 4096
) -> tuple[dict, str]:
    """Returns (payload, source): 'ollama', 'stub', 'openrouter' or 'claude'."""
    selected = provider()
    if selected == "stub":
        # No fallback here either: this branch returns or raises.
        try:
            return await _stub_json(system, user, schema, max_tokens), "stub"
        except Exception as exc:
            raise LlmUnavailable(f"the stub model: {exc}") from exc

    if selected == "ollama":
        # Deliberately no fallback — see the module docstring. The hosted
        # functions are not reachable from here, which is the guarantee
        # test_a_local_failure_never_falls_back_to_a_hosted_model holds.
        try:
            return await _ollama_json(system, user, schema, max_tokens), "ollama"
        except Exception as exc:
            raise LlmUnavailable(f"{OLLAMA_MODEL} at {_ollama_base()}: {exc}") from exc

    try:
        return await _openrouter_json(system, user, schema, max_tokens), "openrouter"
    except Exception as exc:
        # Said even when Claude answers: a fallback nobody sees never gets fixed.
        logger.warning("OpenRouter gave no result, so Claude is asked: %s", exc)
        first = exc
    try:
        return await _claude_json(system, user, schema, max_tokens), "claude"
    except Exception as exc:
        raise LlmUnavailable(f"OpenRouter: {first}; Claude: {exc}") from exc
