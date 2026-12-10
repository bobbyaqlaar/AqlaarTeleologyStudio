---
status: active
scope:
  - services/api/llm.py
  - services/api/tests/conftest.py
  - services/api/tests/test_llm_provider.py
  - apps/web/config/endpoints.json
  - apps/web/playwright.config.ts
  - .env.example
  - .github/workflows/ci-python-fastapi.yml
---
# PB-124 — tests call a local model, never a hosted one

## Problem

**The test suites can call OpenRouter and Anthropic for real, and on this
machine they do.** `services/api/llm.py` is the single LLM entry point:
`generate_json` tries OpenRouter (`:63-94`, `https://openrouter.ai/api/v1/chat/completions`
hardcoded at `:28`) and on any failure retries through Anthropic
(`:45-60`, model `claude-opus-4-8` by default at `:23-27`), raising
`LlmUnavailable` only when both fail. Both are hosted, closed-weights services
reached over the network with a key.

Three things make that reachable from a test run:

1. `services/api/tests/conftest.py:30` loads the gitignored `.env` so the suite
   sees what the app sees (PB-119). That file on this machine carries a
   73-character `OPENROUTER_API_KEY` and a 108-character `ANTHROPIC_API_KEY`
   (read by name, never printed).
2. Four test modules monkeypatch `generate_json`
   (`test_initiative_status.py`, `test_step6_initiatives.py`,
   `test_agents_bpmn_edit_endpoints.py`,
   `services/ingest/industry_agent/tests/test_refine.py`), so the paths they
   cover are safe. Nothing stops a module that does not.
3. The Playwright e2e specs drive the real stack, and its API webServers
   (`apps/web/playwright.config.ts:54-96`) inherit the same `.env`. The proof is
   already in this repository's records: plan S14's Pass 12 quotes the app
   saying *"Gap bridging failed: … 400 Your credit balance is too low to access
   the Anthropic API."* That message only exists because a test run made a real
   billed call to Anthropic.

So the suites are neither reproducible nor free: they depend on a third party's
availability, a credit balance and a model the owner does not hold the weights
to. A run that is green on Monday can be red on Tuesday for a reason that is
nothing to do with this code — and `eval-*.yml` aside, nobody chose that for
`pytest`.

**What exists locally and is not used.** Ollama 0.40.17 is installed
(`/usr/local/bin/ollama`) and answering on `localhost:11434` with ten models,
and its `/api/chat` takes a JSON Schema in `format` and constrains decoding to
it — which is exactly the shape `generate_json` already demands of its
providers. Measured on 2026-12-10 against a copy of `agents_router.py`'s
`TAGS_SCHEMA`: `qwen3:4b` returned schema-valid, semantically sensible JSON
(sales → salesforce, finance → sap-erp) in **23.8s** warm, `phi4-mini` in
32.3s, `falcon3:3b` in 45.9s, and `llama3:8b-instruct-q4_K_M` did not finish
inside 300s. `glm-5.3:cloud` is listed by the same daemon and is **not** a
candidate: `:cloud` means the inference happens on someone else's machine,
which is the thing this record exists to stop.

## Approach

A third provider in the one place that already owns provider choice, selected
by an environment variable, and set on every test surface.

- **`OTS_LLM_PROVIDER=ollama`** makes `generate_json` call the local daemon and
  **nothing else**. The decision that matters: under this provider there is
  **no fallback to a hosted model**. A local failure raises `LlmUnavailable`,
  the same exception every caller already handles
  (`agents_router.py:256,535,775,1010,1241,1566`, `gaps_router.py:241`). A
  fallback would defeat the whole point — a slow or stopped daemon would
  silently put the suite back on a billed, closed-weights call, which is
  precisely the failure this must not have.
- **Unset, nothing changes.** The OpenRouter → Claude chain stays exactly as it
  is for the deployed app; this record does not decide what production uses.
  `two-owners-two-cadences` does not apply — one process reads this variable —
  but the same instinct does: the default path keeps working byte-for-byte.
- **The daemon's URL is an endpoint, so it lives where endpoints live**:
  `apps/web/config/endpoints.json` under `services.ollama.url`, read through
  `endpoint_from_env_or("OTS_OLLAMA_URL", "services.ollama.url")` — environment
  variable, then file, then an error naming the key (PB-118). A literal
  `localhost:11434` in `services/api/**` would be caught by
  `test_no_api_source_file_hardcodes_a_host_and_port`, and that is the check
  working, not an obstacle.
- **The model is not an endpoint**, so it does not go in that file. It is
  `OTS_OLLAMA_MODEL`, defaulting to `qwen3:4b` in source — the same shape
  `OPENROUTER_MODEL` already has at `llm.py:18-22`.
- **The import of `endpoints` must be lazy and two-way.** `llm.py` is imported
  under *two* names: as `llm` by the API app (`uvicorn --app-dir services/api`,
  which puts that directory on `sys.path`) and as `services.api.llm` by
  `services/ingest/industry_agent/refine.py:10`. Verified: from the repository
  root, `import services.api.llm` succeeds while `import endpoints` raises
  `ModuleNotFoundError`. A module-level `from endpoints import …` — the shape
  `fuseki_client.py:9` and `credentials.py:18` use, both of which only ever
  load under the first name — would therefore break the ingest import. So the
  resolution happens inside the call, trying `endpoints` and falling back to
  `services.api.endpoints`, with the reason written beside it.
- **Three test surfaces select it, and each is the one a run actually reads.**
  `services/api/tests/conftest.py` sets it for every pytest module, after
  `load_dotenv` and with `os.environ[...] = ` rather than `setdefault`, so a
  stray `.env` entry cannot put the suite back on a hosted model.
  `apps/web/playwright.config.ts` sets it in the `env` of both API webServers.
  `.github/workflows/ci-python-fastapi.yml` sets it on the pytest step, where
  there is no Ollama at all — and that is the right outcome there, identical to
  today's behaviour with no keys: `LlmUnavailable`, never a hosted call.
- **`.env.example`** gains two commented lines beside the four LLM hints it
  already carries. No secret is added: neither variable is one.

What this does **not** do: it does not change what a developer's own `next dev`
stack uses, because the request was about tests. Flipping that is one exported
variable and no code change.

## Pillars

One line per rule: `applies — how`, `n/a — why`, `gap — <backlog id>`, or `**deviation D<n>**` once the owner has approved it.

- P1 applies — this record precedes the edit. Its seven scope paths are named
  one by one rather than as a glob, and each was checked with
  `pg._any(path, pg.design_scope(text))`, not fnmatch.
- P2 applies — searched first. `grep -rn "generate_json\|LlmUnavailable"` over
  `services/` returns one definition and eleven call sites, all of which already
  handle `LlmUnavailable`, so no caller changes. The minimal change is one new
  coroutine and one branch in `generate_json`; the existing OpenRouter and
  Claude functions are untouched. **No package is added** — the daemon is
  reached with `httpx`, which `llm.py` already imports and which the API
  already depends on. KG impact: one new tracked file (the test).
- P3 gap — PB-103. No LLM call in this repository emits a span today; the new
  provider is wired into the same `generate_json` the other two use, so it
  inherits exactly the instrumentation they have, which is none. This record
  does not close that, and adding tracing to one of three providers would make
  the picture less true, not more.
- P4 applies — `services/api/tests/test_llm_provider.py` fails before and passes
  after, and each assertion is mutated with the mutation confirmed to have
  changed the file first. The blocking path — that selecting Ollama can never
  reach a hosted provider — is tested by making the local call fail and
  asserting the hosted functions were **not entered**, using recording stubs
  rather than a count.
- P7 applies — Python: `async def` beside the existing `_openrouter_json`, same
  `httpx.AsyncClient` shape, same `(payload, source)` return contract, no new
  model class, so no Pydantic question arises. TypeScript: the Playwright config
  gains two string entries in an existing `env` object; no `any`.
- P8 n/a — no telemetry is emitted or configured by this change; no
  `OTEL_EXPORTER_OTLP_*` variable is read or written.
- P9 n/a — no orchestration, no scheduler, no queue. One request, one reply.
- P10 gap — PB-103. The question names `agentsmith/llm_gateway.py` and the
  tenant `models.yaml`; neither is wired into this application's calls, which go
  straight out of `llm.py`, and framework 3.0.0 removed the vendored `runtime/`
  that used to hold the gateway. This change moves a call from one direct path
  to another direct path and makes that honest rather than pretending
  otherwise. It does, however, make the **test** surfaces route to a model whose
  weights are open and local, which is the half of P10's intent that is
  reachable from here.
- P11 applies — the prompts carry engagement content, which is untrusted, and
  that is unchanged. What **is** new and deliberate: the reply is parsed with
  `json.loads` over the daemon's `message.content` and nothing else is executed,
  evaluated or trusted, and the schema is enforced by Ollama's constrained
  decoding rather than by hope. The local daemon is treated as a service that
  can return anything, so a malformed reply raises and becomes
  `LlmUnavailable`, not a half-parsed payload.
- P12 applies — the local daemon needs **no credential**, and none is sent to
  it. The two hosted keys keep being read by name from the environment, in the
  functions that already read them; this change adds no key, logs none, and
  prints none. Selecting Ollama means those keys are never read at all for that
  call, which is one fewer place a key can travel to.
- P13 applies — nothing gets weaker, and the one thing that could have is the
  reason for the no-fallback rule: a fallback would make a check that is
  supposed to guarantee "no hosted call" pass while a hosted call happened.
  `test_no_api_source_file_hardcodes_a_host_and_port` keeps its teeth: the
  daemon URL goes in the config file instead of being exempted from that sweep,
  so the exemption list does not grow. The new tests state what they covered.
- P14 applies — `.agent-rfc/fixtures/knowledge_graph.json` goes stale on one new
  tracked file and is regenerated in the same commit, the file `git add`ed
  first. `apps/web/ci-baseline.json` must not rise: tsc 38, eslint 14 against a
  committed 543 that PB-120 owns. `apps/web/config/endpoints.json` is itself a
  fixture two sweeps read — `test_endpoints_config.py` parses it against
  `docker-compose.yml`, and adding a service with no published port must not
  break that pairing, which is asserted.
- P15 applies — `generate_json` already returns a `source` string with its
  payload, and the new path returns `"ollama"`, so a caller and a reader can
  tell which model answered rather than inferring it. When the daemon is absent
  the error names it and names the URL it tried, so "the check did not run"
  reads differently from "the model declined".
- P16 applies — this is the pillar the no-fallback decision answers. Under
  `OTS_LLM_PROVIDER=ollama` there is exactly one rung: a connection error, a
  non-2xx, a reply that is not JSON, or a missing message all raise
  `LlmUnavailable` carrying the reason, and control reaches the caller's
  existing `except LlmUnavailable` — which every one of the eleven call sites
  already has, and which the product already renders as a named failure rather
  than a fabricated result. The next rung receives no partial payload: the
  parse either produces a dict or raises.

## Deviations

none

<!-- Any rule you cannot follow: ASK THE OWNER FIRST, then
     `- D1 — P<id> or lever — what and why — approval: A-xxxxxxxx`,
     where the id comes from the owner running `agentsmith approve`. -->

## Dependencies

none — direct or transitive. The daemon is reached with `httpx`, already
imported by `llm.py:16` and already in `services/api/requirements.txt`. No
`ollama` client package is added: the HTTP call is six lines and a package
would be a second way to spell them. `uv.lock` is unchanged.

<!-- Packages added, direct and transitive (diff the lock file). -->

## Levers

- `provenance-and-precedence` — the question this record answers twice. Which
  source wins for the URL: environment variable, then
  `apps/web/config/endpoints.json`, then an error naming the key (PB-118). And
  which provider wins: `OTS_LLM_PROVIDER`, read in one place, with the default
  leaving today's chain untouched.
- `when-the-fallback-fails` — under
  Ollama there is deliberately **no** second rung. A fallback to OpenRouter or
  Anthropic would turn a guarantee into a hope: the suite would appear local
  while quietly billing a hosted call whenever the daemon was slow or stopped.
  Control goes to `LlmUnavailable`, which every caller already handles.
- `declared-vs-enforced` — "tests do not call hosted models" is enforced in the
  three places a run actually reads (`conftest.py`, `playwright.config.ts`, the
  CI step), not declared in prose. A test asserts the hosted functions are not
  entered when the local call fails.
- `test-that-cannot-fail` — the risk in a test like this is asserting that a
  stub was not called while nothing could have called it. The assertions use
  recording stubs installed over `_openrouter_json` and `_claude_json` and are
  mutation-checked, so a test that would pass with the branch removed is caught.
- `environment-parity` — the three test surfaces are configured the same way
  and by the same variable, so "the tests" means one thing whether it is pytest
  here, Playwright here, or CI. Where they differ is stated rather than
  discovered: CI has no daemon, so its answer is `LlmUnavailable` — which is
  also its answer today, measured, because the suite still reads **438 passed**
  with both hosted keys emptied. No test depends on a hosted call; they only
  risk one. The local daemon needs no credential, so nothing new travels
  between environments (PB-119).
- `single-source-of-truth` — provider choice stays in `llm.py`, the one module
  that already owns it. No caller learns the name of a provider, and the eleven
  call sites are untouched.
- `run-the-gates-ci-lists` — the CI pytest step gets the variable too, so the
  guarantee is the same in CI as on this machine, where the answer there is
  `LlmUnavailable` because no daemon exists — the same answer it gives today
  with no keys.
