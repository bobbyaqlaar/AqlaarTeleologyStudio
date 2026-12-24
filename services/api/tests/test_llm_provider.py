"""PB-124 — a test run calls the local model, and can never call a hosted one.

`generate_json` has always been OpenRouter first, Anthropic second
(`llm.py:97-107`). Both are hosted, closed-weights services reached with a key,
and `conftest.py` loads the `.env` that holds those keys, so an unmocked call
from a test went out over the network and was billed. The record of that is in
this repository: plan S14's Pass 12 quotes the app reporting
"Your credit balance is too low to access the Anthropic API" during a Playwright
run.

`OTS_LLM_PROVIDER=ollama` routes the one entry point to a local daemon and
**removes the fallback**. The no-fallback half is the one that matters and is
the one that could rot silently, so it is tested by making the local call fail
and asserting the two hosted functions were never entered — with recording
stubs, not a count.

Nothing here contacts a network. The daemon itself is stubbed; the live daemon
is exercised by test_llm_live_ollama.py, which is opt-in and says so when it did
not run (PB-129). The stub provider's answers are tested in test_llm_stub.py.
"""

from __future__ import annotations

import asyncio
import json
import re
from pathlib import Path

import pytest

import conftest
import llm

API_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = API_DIR.parents[1]

SCHEMA = {
    "type": "object",
    "properties": {"ok": {"type": "boolean"}},
    "required": ["ok"],
    "additionalProperties": False,
}


class _Recorder:
    """A stand-in that remembers whether it was entered at all."""

    def __init__(self, result: object = None, boom: Exception | None = None) -> None:
        self.calls = 0
        self._result = result
        self._boom = boom

    def __call__(self, *args: object, **kwargs: object) -> object:
        self.calls += 1
        if self._boom is not None:
            raise self._boom
        return self._result

    async def acall(self, *args: object, **kwargs: object) -> object:
        return self(*args, **kwargs)


@pytest.fixture
def no_hosted(monkeypatch: pytest.MonkeyPatch) -> tuple[_Recorder, _Recorder]:
    """Both hosted providers, replaced by recorders that fail if entered."""
    openrouter = _Recorder(boom=AssertionError("OpenRouter was called"))
    claude = _Recorder(boom=AssertionError("Anthropic was called"))
    monkeypatch.setattr(llm, "_openrouter_json", openrouter.acall)
    monkeypatch.setattr(llm, "_claude_json", claude.acall)
    return openrouter, claude


def test_the_suite_itself_selects_the_local_provider() -> None:
    """conftest.py sets it, so an unmocked call in ANY module stays local."""
    assert llm.provider() == "ollama"


def test_the_conftest_overrides_a_dotenv_that_says_otherwise(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    conftest = (API_DIR / "tests" / "conftest.py").read_text()
    assert 'os.environ["OTS_LLM_PROVIDER"] = "ollama"' in conftest, (
        "conftest must ASSIGN the provider; setdefault would let a .env win"
    )
    # And provider() reads the environment live rather than at import.
    monkeypatch.setenv("OTS_LLM_PROVIDER", "hosted")
    assert llm.provider() == "hosted", "provider() ignores the environment"
    monkeypatch.setenv("OTS_LLM_PROVIDER", "ollama")
    assert llm.provider() == "ollama", "provider() ignores the environment"


def test_an_unset_provider_leaves_the_hosted_chain_alone(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("OTS_LLM_PROVIDER", raising=False)
    assert llm.provider() == "hosted"
    # `OTS_LLM_PROVIDER=` in a .env is the same as leaving it out.
    monkeypatch.setenv("OTS_LLM_PROVIDER", "")
    assert llm.provider() == "hosted"


@pytest.mark.parametrize("value", ["Ollama", "Stub", "stub ", "openrouter", "none"])
def test_an_unrecognised_provider_is_refused_and_reaches_no_model(
    monkeypatch: pytest.MonkeyPatch,
    no_hosted: tuple[_Recorder, _Recorder],
    value: str,
) -> None:
    """PB-129. Until now every one of these selected the hosted, billed chain.

    A typo must not silently mean "local" (PB-124), and it must not silently
    mean "billed" either, so it means neither.
    """
    openrouter, claude = no_hosted
    monkeypatch.setenv("OTS_LLM_PROVIDER", value)
    with pytest.raises(llm.LlmUnavailable) as raised:
        asyncio.run(llm.generate_json("s", "u", SCHEMA))
    assert (openrouter.calls, claude.calls) == (0, 0), "a typo reached a hosted model"
    message = str(raised.value)
    assert repr(value) in message, message
    assert "hosted, ollama, stub" in message, "it does not say what is accepted"


@pytest.mark.parametrize("profile", ["dev", "development", "local", "test", "testing"])
def test_the_stub_runs_in_a_named_dev_profile(
    monkeypatch: pytest.MonkeyPatch, profile: str
) -> None:
    monkeypatch.setenv("OTS_LLM_PROVIDER", "stub")
    monkeypatch.setenv("ENVIRONMENT", profile)
    assert llm.provider() == "stub"


@pytest.mark.parametrize("profile", ["production", "staging", "prod", "", None])
def test_the_stub_is_refused_anywhere_else(
    monkeypatch: pytest.MonkeyPatch,
    no_hosted: tuple[_Recorder, _Recorder],
    profile: str | None,
) -> None:
    """Fail closed: an unset ENVIRONMENT is not a dev profile (see auth.py)."""
    openrouter, claude = no_hosted
    monkeypatch.setenv("OTS_LLM_PROVIDER", "stub")
    if profile is None:
        monkeypatch.delenv("ENVIRONMENT", raising=False)
    else:
        monkeypatch.setenv("ENVIRONMENT", profile)
    with pytest.raises(llm.LlmUnavailable, match=profile or "unset"):
        asyncio.run(llm.generate_json("s", "u", SCHEMA))
    assert (openrouter.calls, claude.calls) == (0, 0)


@pytest.mark.parametrize(
    ("value", "environment"), [("stub", "production"), ("Ollama", "development")]
)
def test_the_api_does_not_start_on_a_refused_provider(
    monkeypatch: pytest.MonkeyPatch, value: str, environment: str
) -> None:
    """A deployment that would serve invented drafts must not come up at all.

    Auth is `required` here, so the refusal is the provider's and not the
    neighbouring auth-off guard's.
    """
    import main

    monkeypatch.setenv("OTS_AUTH_MODE", "required")
    monkeypatch.setenv("ENVIRONMENT", environment)
    monkeypatch.setenv("OTS_LLM_PROVIDER", value)

    async def _start() -> None:
        async with main.lifespan(main.app):
            pass

    with pytest.raises(llm.LlmUnavailable, match="OTS_LLM_PROVIDER"):
        asyncio.run(_start())


def test_a_stub_failure_never_falls_back_to_a_hosted_model(
    monkeypatch: pytest.MonkeyPatch, no_hosted: tuple[_Recorder, _Recorder]
) -> None:
    """PB-124's guarantee, for the new branch."""
    openrouter, claude = no_hosted
    monkeypatch.setenv("OTS_LLM_PROVIDER", "stub")
    monkeypatch.setenv("ENVIRONMENT", "testing")
    # SCHEMA belongs to no drafting agent, so the stub cannot answer it.
    with pytest.raises(llm.LlmUnavailable, match="stub"):
        asyncio.run(llm.generate_json("s", "u", SCHEMA))
    assert (openrouter.calls, claude.calls) == (0, 0)


def test_the_local_provider_answers_and_names_itself(
    monkeypatch: pytest.MonkeyPatch, no_hosted: tuple[_Recorder, _Recorder]
) -> None:
    openrouter, claude = no_hosted
    monkeypatch.setenv("OTS_LLM_PROVIDER", "ollama")

    async def _local(system: str, user: str, schema: dict, max_tokens: int) -> dict:
        return {"ok": True}

    monkeypatch.setattr(llm, "_ollama_json", _local)
    payload, source = asyncio.run(llm.generate_json("s", "u", SCHEMA))

    assert payload == {"ok": True}
    assert source == "ollama", "the caller cannot tell which model answered"
    assert (openrouter.calls, claude.calls) == (0, 0)


def test_a_local_failure_never_falls_back_to_a_hosted_model(
    monkeypatch: pytest.MonkeyPatch, no_hosted: tuple[_Recorder, _Recorder]
) -> None:
    """The guarantee. A fallback here would bill a closed-weights call."""
    openrouter, claude = no_hosted
    monkeypatch.setenv("OTS_LLM_PROVIDER", "ollama")

    async def _down(system: str, user: str, schema: dict, max_tokens: int) -> dict:
        raise OSError("connection refused")

    monkeypatch.setattr(llm, "_ollama_json", _down)

    with pytest.raises(llm.LlmUnavailable) as raised:
        asyncio.run(llm.generate_json("s", "u", SCHEMA))

    assert "connection refused" in str(raised.value), (
        "the failure does not say what went wrong"
    )
    assert openrouter.calls == 0, "a local failure reached OpenRouter"
    assert claude.calls == 0, "a local failure reached Anthropic"


def test_the_hosted_chain_still_works_when_it_is_selected(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The default path is untouched: this change adds a branch, not a rewrite."""
    monkeypatch.setenv("OTS_LLM_PROVIDER", "hosted")
    reached = _Recorder(result={"ok": True})

    async def _openrouter(*args: object, **kwargs: object) -> dict:
        return reached()

    monkeypatch.setattr(llm, "_openrouter_json", _openrouter)
    payload, source = asyncio.run(llm.generate_json("s", "u", SCHEMA))

    assert (payload, source) == ({"ok": True}, "openrouter")
    assert reached.calls == 1


def test_the_local_call_asks_for_the_schema_and_no_streaming(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """What goes on the wire, read off the request rather than assumed."""
    sent: dict = {}

    class _Response:
        status_code = 200

        @staticmethod
        def raise_for_status() -> None:
            return None

        @staticmethod
        def json() -> dict:
            return {"message": {"content": json.dumps({"ok": True})}}

    class _Client:
        def __init__(self, *args: object, **kwargs: object) -> None:
            pass

        async def __aenter__(self) -> "_Client":
            return self

        async def __aexit__(self, *args: object) -> None:
            return None

        async def post(self, url: str, json: dict) -> _Response:  # noqa: A002
            sent["url"] = url
            sent["body"] = json
            return _Response()

    monkeypatch.setattr(llm.httpx, "AsyncClient", _Client)
    monkeypatch.setenv("OTS_OLLAMA_MODEL", "qwen3:4b")

    payload = asyncio.run(llm._ollama_json("sys", "usr", SCHEMA, 2048))

    assert payload == {"ok": True}
    assert sent["url"].endswith("/api/chat"), sent["url"]
    assert sent["body"]["model"] == "qwen3:4b"
    assert sent["body"]["stream"] is False, "a streamed reply is not one JSON body"
    assert sent["body"]["format"] == SCHEMA, (
        "the schema is not sent, so decoding is not constrained to it"
    )
    assert sent["body"]["messages"][0]["content"] == "sys"
    assert sent["body"]["messages"][1]["content"] == "usr"
    assert "Authorization" not in str(sent["body"]), "a credential went to the daemon"


def test_the_daemon_url_comes_from_the_config_file_not_a_literal() -> None:
    from endpoints import endpoint

    configured = endpoint("services.ollama.url")
    assert configured.startswith("http"), configured
    assert llm._ollama_base() == configured


def test_an_environment_variable_wins_over_the_file(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """PB-118's precedence, which this endpoint obeys like every other."""
    from endpoints import endpoint

    monkeypatch.setenv("OTS_OLLAMA_URL", "http://ollama.example:1234")
    assert llm._ollama_base() == "http://ollama.example:1234"
    monkeypatch.delenv("OTS_OLLAMA_URL")
    assert llm._ollama_base() == endpoint("services.ollama.url")


def test_llm_is_importable_under_both_of_its_names() -> None:
    """refine.py imports it as services.api.llm; uvicorn imports it as llm.

    A module-level `from endpoints import ...` would pass the second and break
    the first, and nothing else in the suite would notice.
    """
    import os
    import subprocess
    import sys

    # Under the stub, provider() also reaches auth.py, and the answer comes from
    # llm_stub.py: every sibling this module imports, under the long name.
    code = (
        "import services.api.llm as m; print(m.provider(), m._ollama_base(), "
        "m._sibling('llm_stub').__name__)"
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        env={**os.environ, "OTS_LLM_PROVIDER": "stub", "ENVIRONMENT": "testing"},
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.split() == [
        "stub",
        llm._ollama_base(),
        "services.api.llm_stub",
    ]


def test_the_e2e_webservers_select_the_stub() -> None:
    """PB-129: e2e no longer waits for inference. test_llm_live_ollama.py is
    what covers the real daemon now."""
    config = (REPO_ROOT / "apps" / "web" / "playwright.config.ts").read_text()
    assert re.findall(r'OTS_LLM_PROVIDER: "(\w+)"', config) == ["stub", "stub"], (
        "both API webServers must select it; one left out is one hosted call away"
    )


def test_ci_selects_the_local_provider_for_pytest() -> None:
    import yaml

    workflow = yaml.safe_load(
        (REPO_ROOT / ".github" / "workflows" / "ci-python-fastapi.yml").read_text()
    )
    # The step that RUNS pytest, not the one that pip-installs it: a looser
    # filter matched "Install dependencies" and would have demanded the variable
    # somewhere it means nothing.
    steps = [
        step
        for job in workflow["jobs"].values()
        for step in job.get("steps", [])
        if "python -m pytest" in str(step.get("run", ""))
    ]
    assert len(steps) == 1, (
        f"expected exactly one step running pytest, found {len(steps)}"
    )
    for step in steps:
        assert step.get("env", {}).get("OTS_LLM_PROVIDER") == "ollama", (
            f"step {step.get('name')!r} can reach a hosted model"
        )


@pytest.mark.parametrize(
    ("outcomes", "says"),
    [
        ([], None),
        (["skipped"], "NOT RUN"),
        (["passed"], "passed"),
        (["failed"], "FAILED"),
        (["error"], "FAILED"),
        (["passed", "error"], "FAILED"),  # passed, then its cleanup broke
    ],
)
def test_the_live_test_reports_not_run_apart_from_passed(
    outcomes: list[str], says: str | None
) -> None:
    """PB-129: a skip must not read as a pass."""
    verdict = conftest.live_ollama_verdict(outcomes)
    if says is None:
        assert verdict is None
        return
    assert verdict is not None and says in verdict
    assert [w for w in ("NOT RUN", "passed", "FAILED") if w in verdict] == [says]


def test_the_live_test_is_skipped_only_when_nobody_asked_for_it() -> None:
    """Run for real, both ways. Asked for, with no daemon to reach, it fails."""
    import os
    import subprocess
    import sys

    def _run(**extra: str) -> tuple[int, str]:
        env = {k: v for k, v in os.environ.items() if k != "OTS_LIVE_OLLAMA"}
        result = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"]
            + [str(API_DIR / "tests" / "test_llm_live_ollama.py")],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            env={**env, **extra},
        )
        return result.returncode, result.stdout

    code, out = _run()
    assert code == 0 and "1 skipped" in out, out
    assert "LIVE OLLAMA TEST: NOT RUN" in out, out

    # Port 9 is "discard": nothing listens there.
    code, out = _run(OTS_LIVE_OLLAMA="1", OTS_OLLAMA_URL="http://127.0.0.1:9")
    assert code == 1, out
    assert "LIVE OLLAMA TEST: FAILED" in out, out
    assert "skipped" not in out, out
