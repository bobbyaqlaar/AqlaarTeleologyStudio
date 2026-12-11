"""PB-130 — a model call must not stop every other request on the API.

The API is one event loop per worker. Anything a model call does synchronously
inside ``async def generate_json`` stops ``progress``, ``health`` and every
other request on that worker until it returns. Measured before this file
existed: the hosted chain's Anthropic fallback called the synchronous SDK
inline, and a 50 ms ticker beside a 2.0s fallback call ran **0** times.

Each test runs a ticker task beside one slow model call and asserts the
longest stretch the ticker could not run stayed short. The longest stall, not
the tick count: a call that awaits for half its time and blocks for the other
half still ticks plenty, and it still stops every other request while it
blocks.

The fakes stand in for the SDK and the transport, NOT for the function under
test, and they behave the way the real ones do: the sync SDK blocks its thread
and the async one awaits. So the stall assertion cannot tell which client the
code chose; it passes only if the loop actually stayed free. One assertion
does pin the choice: ``asyncio.to_thread`` around the sync client would also
free the loop, but it holds a thread of the default executor that every
``to_thread`` DB read in the API shares, so the record rejects it and the
hosted test asserts the async client was opened once and closed once.

Each test also asserts the slow call DID take its full duration, so a fake that
returned at once cannot make it pass. Nothing here contacts a network.
"""

from __future__ import annotations

import asyncio
import json
import time
import types
from collections.abc import Awaitable
from typing import TypeVar

import anthropic
import httpx
import pytest

import llm

SCHEMA = {
    "type": "object",
    "properties": {"ok": {"type": "boolean"}},
    "required": ["ok"],
    "additionalProperties": False,
}

# The slow call, and how often the ticker wants to run beside it. On a free loop
# the longest stall is ~TICK_S; a call that holds the loop for its duration
# makes it ~SLOW_CALL_S. The ceiling sits at half of that, far from both, so
# scheduler jitter on a loaded CI runner cannot flip it.
SLOW_CALL_S = 0.5
TICK_S = 0.02
MAX_STALL_S = SLOW_CALL_S / 2

T = TypeVar("T")


async def _stall_during(call: Awaitable[T]) -> tuple[T, float, float]:
    """Await ``call`` with a ticker beside it: (result, longest stall, seconds).

    The longest stall is the widest gap between consecutive moments the loop
    let the ticker run, counting the call's start and end as moments.
    """
    stamps: list[float] = []

    async def _ticker() -> None:
        while True:
            await asyncio.sleep(TICK_S)
            stamps.append(time.perf_counter())

    ticker = asyncio.create_task(_ticker())
    await asyncio.sleep(0)  # let the ticker start before the call does
    started = time.perf_counter()
    try:
        result = await call
    finally:
        ended = time.perf_counter()
        ticker.cancel()
    moments = [started, *(s for s in stamps if started <= s <= ended), ended]
    stall = max(b - a for a, b in zip(moments, moments[1:]))
    return result, stall, ended - started


def _reply() -> types.SimpleNamespace:
    """The shape of an Anthropic Messages response, as llm reads it."""
    text = types.SimpleNamespace(type="text", text=json.dumps({"ok": True}))
    return types.SimpleNamespace(stop_reason="end_turn", content=[text])


class _SyncSdk:
    """anthropic.Anthropic: its network call blocks the calling thread."""

    def __init__(self, *args: object, **kwargs: object) -> None:
        self.messages = self

    def create(self, **kwargs: object) -> types.SimpleNamespace:
        time.sleep(SLOW_CALL_S)
        return _reply()


class _AsyncSdk:
    """anthropic.AsyncAnthropic: its network call awaits."""

    used = 0
    closed = 0

    def __init__(self, *args: object, **kwargs: object) -> None:
        type(self).used += 1
        self.messages = self

    async def __aenter__(self) -> "_AsyncSdk":
        return self

    async def __aexit__(self, *args: object) -> None:
        type(self).closed += 1

    async def create(self, **kwargs: object) -> types.SimpleNamespace:
        await asyncio.sleep(SLOW_CALL_S)
        return _reply()


def test_the_hosted_fallback_does_not_hold_the_event_loop(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """OpenRouter fails, Claude answers slowly, and the loop keeps running."""
    monkeypatch.setenv("OTS_LLM_PROVIDER", "hosted")

    async def _openrouter_down(*args: object, **kwargs: object) -> dict:
        raise RuntimeError("OpenRouter down")

    monkeypatch.setattr(llm, "_openrouter_json", _openrouter_down)
    monkeypatch.setattr(_AsyncSdk, "used", 0)
    monkeypatch.setattr(_AsyncSdk, "closed", 0)
    monkeypatch.setattr(anthropic, "Anthropic", _SyncSdk)
    monkeypatch.setattr(anthropic, "AsyncAnthropic", _AsyncSdk)

    (payload, source), stall, elapsed = asyncio.run(
        _stall_during(llm.generate_json("s", "u", SCHEMA))
    )

    assert (payload, source) == ({"ok": True}, "claude"), (
        "the fallback did not answer, so nothing below measured it"
    )
    assert elapsed >= SLOW_CALL_S * 0.9, (
        f"the call took {elapsed:.2f}s, so the fake never slowed it down"
    )
    assert stall < MAX_STALL_S, (
        f"the event loop was held for {stall:.2f}s of a {elapsed:.2f}s Claude "
        "call: every other request on this worker waited for it (PB-130)"
    )
    assert (_AsyncSdk.used, _AsyncSdk.closed) == (1, 1), (
        f"async client opened {_AsyncSdk.used}x, closed {_AsyncSdk.closed}x: "
        "expected one AsyncAnthropic per call, closed by async with"
    )


def test_the_local_model_call_does_not_hold_the_event_loop(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The ollama path, through real httpx, with a daemon that answers slowly.

    Green before PB-130 and kept as a guard: the measurement found this path
    frees the loop, and a synchronous call added to it later would not.
    """
    monkeypatch.setenv("OTS_LLM_PROVIDER", "ollama")
    real_client = httpx.AsyncClient
    asked: list[str] = []

    async def _slow_daemon(request: httpx.Request) -> httpx.Response:
        asked.append(request.url.path)
        await asyncio.sleep(SLOW_CALL_S)
        return httpx.Response(
            200, json={"message": {"content": json.dumps({"ok": True})}}
        )

    def _client(*args: object, **kwargs: object) -> httpx.AsyncClient:
        return real_client(*args, transport=httpx.MockTransport(_slow_daemon), **kwargs)

    monkeypatch.setattr(llm.httpx, "AsyncClient", _client)

    (payload, source), stall, elapsed = asyncio.run(
        _stall_during(llm.generate_json("s", "u", SCHEMA))
    )

    assert (payload, source) == ({"ok": True}, "ollama")
    assert asked == ["/api/chat"], f"the daemon was asked {asked}"
    assert elapsed >= SLOW_CALL_S * 0.9, (
        f"the call took {elapsed:.2f}s, so the fake daemon never slowed it down"
    )
    assert stall < MAX_STALL_S, (
        f"the event loop was held for {stall:.2f}s of a {elapsed:.2f}s local model call"
    )
