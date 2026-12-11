---
status: active
scope:
  - services/api/llm.py
  - services/api/tests/test_llm_provider.py
  - services/api/tests/test_llm_event_loop.py
  - docs/PRODUCT_BACKLOG.md
  - docs/PRODUCT_ARCHIVE.md
  - docs/review-levers.md
  - handoff.md
  - .agent-rfc/fixtures/knowledge_graph.json
---
# PB-130 — one model call makes every other request wait

## Problem

PB-128 read the `demo-script` trace and found `POST gaps/{eng}/o2c/analyze`
at 79.0s with a plain `GET …/progress` at 40.8s during it, against 1.5–1.9s
idle. The row lists four candidate causes (event loop, Postgres pool, Fuseki,
ollama holding the machine) and says none of them is established. This record
**measured** them before naming one.

### What was measured, 2026-12-12, this machine

Harness: four probes per round, fired together, once a second.

- `loop`: `GET /openapi.json`. It touches no DB and no Fuseki, so it reads
  only whether the API's event loop is free.
- `progress`: the call the trace measured.
- `fuseki`: a SPARQL select on the same graph, sent to Fuseki directly with no
  API involved.
- `pg`: `select count(*) from engagements`, sent to Postgres directly with no
  API involved.

In each round the CPU of `llama-server`, the Docker VM and python was sampled
with `ps`, plus `vm_stat` swap-outs and the 1-minute load average. The API was
started exactly as `playwright.config.ts` starts it (`OTS_LLM_PROVIDER=ollama`).
Model `qwen3:4b`; `ollama ps` reports `3.2 GB, 100% GPU, context 4096`.

| phase | loop med / max | progress med / max | fuseki direct max | pg direct max |
|-------|----------------|--------------------|-------------------|---------------|
| idle, 1 worker | 0.016 / 0.283s | 0.243 / 1.18s | 0.90s | 0.07s |
| `gaps/analyze` in flight, 1 worker (341.0s) | 0.053 / **0.857s** | 1.60 / **15.7s** | **11.0s** | **7.1s** |
| **ollama called directly, API idle** (114.3s) | 0.081 / **0.394s** | 1.75 / **22.4s** | **8.9s** | **3.7s** |
| idle, 2 workers | 0.034 / 0.525s | 0.573 / 3.00s | 1.31s | 0.15s |
| `gaps/analyze` in flight, 2 workers (365.4s) | 0.305 / **0.819s** | 7.43 / **59.7s** | **11.0s** | **6.0s** |

**What that settles, one candidate at a time:**

1. **The event loop: not the cause on this path.** `/openapi.json` never
   exceeded 0.86s while `progress` reached 15.7s on the same process.
   `_ollama_json` awaits an `httpx.AsyncClient` as the handoff said it does,
   and the probe confirms it.
2. **The Postgres pool and Fuseki: they slow down, but not because of the
   API.** Both slow down when queried **directly**, and they do so in the row
   where the API is not involved at all: ollama was called directly, and
   Fuseki reached 8.9s and Postgres 3.7s.
3. **ollama's CPU: no.** `llama-server` read 19–41% out of 800% (eight
   cores). The model runs on the GPU.
4. **Two workers: worse, not better.** `progress` max went from 15.7s to 59.7s
   with the second process. That is what memory pressure predicts and the
   opposite of what a blocked loop predicts.

**What it is: host memory.** The machine has 8 GB of unified memory. The Docker
VM is allotted 4 GB, and `ots-fuseki-1` holds 2.0 GB of that. `llama-server`
is 2.96 GB resident, and on unified memory a GPU-resident model cannot be paged
out, so the VM is. Read during the runs:

- swap in use 3.76 GB, later 4.75 GB of 6 GB;
- free memory 55–65 MB;
- **~580k swap-outs during one 114s direct ollama call**, and ~1.68M during one
  `analyze`;
- the Docker VM's own host RSS 220 MB, because most of it is paged out;
- the 1-minute load average 6 → 30 (direct call) and 3 → 45 (`analyze`).

Every Fuseki and Postgres read pays page faults to bring the VM back in, and
`progress` makes both kinds of read. That is the 40.8s.

**Two readings this record does not explain away.**

- `analyze` took **341s and 365s** here, against the trace's 79.0s, and **both
  returned `source: heuristic`**. The model call failed, and
  `gaps_router.py`'s `except LlmUnavailable: pass` swallowed it with no log
  line. **Measured afterwards**, by rebuilding the route's own prompt (140
  tasks, 13,529 chars) and calling `generate_json` in-process. After 324.2s it
  failed with `Unterminated string starting at: line 157 column 18 (char
  8958)`: the reply ran out at `max_tokens=2048`. The prompt says "at most 6
  suggestions", but `GAP_SCHEMA` has no `maxItems`, so constrained decoding lets
  the model keep writing. That is also why this call is so long. Declared,
  not fixed here: PB-131, see § Not done.
- The trace's 79.0s and today's 341s are on the same machine, so how much
  pressure there is depends on what else is resident. That is consistent with
  the memory reading and is one more reason not to fit a budget to it.

### The production half of the question: a real event-loop block, measured

The row asks whether this happens in production, where the stub PB-129 would
hide it. Production does not use ollama. It uses the hosted chain, and there
the loop **is** held.

`generate_json` is `async`, but its Anthropic fallback (`_claude_json`) calls
the **synchronous** `anthropic.Anthropic().messages.create` inline. Measured
in-process with a 50 ms ticker task beside a fallback call whose SDK call takes
2.0s: **the ticker ran 0 times in 2.01s.**

Every request on the API stops for the whole Claude call, whenever OpenRouter
fails. With `thinking: adaptive` that call takes tens of seconds. It is the
same symptom as the row's, from a different cause, on the path users actually
run.

## Approach

**A — the hosted fallback stops holding the loop. `services/api/llm.py`.**

`_claude_json` becomes `async` and calls `anthropic.AsyncAnthropic`, the
SDK's own async client. That client is already installed: the pin is
`anthropic>=0.79.0` and 2.20.0 resolves. `generate_json` awaits it.

Rejected: `asyncio.to_thread(_claude_json, …)`. It frees the loop, but each
call would hold one thread of the default executor for the whole call. That
is the same pool `progress`, `get_engagement`, `health` and every other
`to_thread` DB read in this API share, at `min(32, cpu+4)` = 12 threads here.
A burst of slow fallbacks would starve those reads, which is the same symptom
again by a different route.

**The client is created per call, in `async with`, and is not cached.** The
`@lru_cache` on `_anthropic_client` goes. `services/ingest/industry_agent/
refine.py:113` runs `asyncio.run` once per proposal, and an `AsyncAnthropic`
cached across calls would hold an HTTP pool bound to a loop that has already
closed. Per-call is also the shape `_ollama_json` and `_openrouter_json`
already have. Missing credentials still surface: the SDK raises, and
`generate_json` turns that into `LlmUnavailable` as it did before.

**B — a test that fails if any model call holds the loop.
`services/api/tests/test_llm_event_loop.py` (new).**

A ticker task runs beside one slow (0.5s) model call, and the test asserts the
**longest stall** stayed under half the call. It measures the longest stall,
not the number of ticks: the first mutation run (S2, recorded in the review) showed that a call which awaits
for half its time and blocks for the other half still ticks plenty.

The fakes sit at the **SDK and transport seams**, not at `_claude_json`.
`anthropic.Anthropic` blocks its thread with `time.sleep`, and
`anthropic.AsyncAnthropic` awaits. So the stall assertion cannot tell which
client the code chose, and today's code fails it for the right reason: held
for 0.51s of a 0.51s call.

One assertion **does** pin the choice. The async client must be opened once
and closed once, because `to_thread` would also free the loop and is rejected
above for the executor pool.

The ollama test drives real `httpx` with a `MockTransport` whose handler
awaits. It passes on today's code, and it is there because the measurement
says this path is fine: a synchronous call added to `_ollama_json` later makes
it fail. Each test also asserts the slow call **did** take its duration, and
that the answer came from the provider it names.

**C — the record carries the measured cause, and the backlog row says what is
left and whose call it is.** PB-130 stays **open**. Nothing in this commit
makes `demo-script` pass on this machine, and it would be false to say
otherwise.

The remaining remedies are all trades of the owner's: more host memory, or a
smaller Docker VM allotment or Fuseki heap; a smaller model or context; ollama
`keep_alive: 0` (frees the memory between calls but pays a reload on each
call); running ollama on another host; or PB-129's stub.

### Not done, and why

- **No budget is raised.** `budgets.test.ts` is untouched.
- **PB-129 is not taken.**
- **The silent fail-open in `gaps_router.analyze` is not changed.** It is its own row,
  PB-131, filed with this measurement. Of the six other callers in
  `agents_router.py`, five raise a 502 naming the failure. Only `:775` fails
  open the same way (`grep-for-siblings`).
- **The synchronous `get_session()` reads inside `async def` handlers**
  (`gaps_router.analyze:195` and others) are not swept. They hold the loop for
  the length of one DB read. The probe shows they were not the cause here
  (loop max 0.86s), but under swap a DB read reached 7.1s. Filed as PB-132 with
  that reading, not folded in.

## Pillars

- P1 applies — this record, written after the five measured phases above and before any code; every path checked with `pg._any(path, pg.design_scope(text))` before it is edited.
- P2 applies — no new dependency: `anthropic.AsyncAnthropic` ships in the already-pinned SDK. One function changes shape (sync → async) and one helper (`_anthropic_client`) is removed rather than left beside it.
- P3 gap — PB-103. No model call emits a span, which is why this cause had to be found with a probe harness and `vm_stat` instead of a trace. With spans, the loop-free/DB-slow split above would be one query.
- P4 applies — the hosted-path test is shown red on HEAD's `llm.py` ("held for 0.51s of a 0.51s Claude call") and green after; all 8 test-side assertions are mutated to demand something false, and 4 source-side mutations (the sync client back, a `time.sleep` in `_ollama_json`, `to_thread` around the sync client, a client never closed) — each confirmed by hash to have changed the file and restored, all 12 firing. Both suites run; counts in the review.
- P7 applies — Python 3.12, `async`/`await` end to end on the model path; no `asyncio.run` inside the API; `ruff check` and `ruff format --check` at the CI pin.
- P8 gap — PB-103: the CLAUDE.md requirement to emit a span per LLM invocation is unmet on this path and stays so; this change adds no telemetry and reads no `OTEL_*`.
- P9 n/a — no orchestration; one function's I/O model changes.
- P10 applies — the hosted chain's order (OpenRouter, then Claude) and the ollama no-fallback guarantee are unchanged; `test_a_local_failure_never_falls_back_to_a_hosted_model` keeps proving the second, with its recorder now awaited the way the real function is.
- P11 n/a — reads no new untrusted content; the prompt and the parsed reply are handled exactly as before.
- P12 applies — the Anthropic key is still read by the SDK from `ANTHROPIC_API_KEY` in the environment (PB-119); nothing logs or echoes it, and the tests set no real key.
- P13 applies — the new test asserts the slow call actually took its duration, so it cannot pass on a fake that returns at once (`test-that-cannot-fail`), and it fakes the SDK seam rather than `_claude_json`, so it cannot be satisfied by stubbing the function under test.
- P14 n/a — no fixture or golden goes stale; the KG fixture is rebuilt by its own command and committed only if it moves.
- P15 applies — "progress took 40.8s" pointed equally at four causes. The harness separates them by giving each its own probe, and the record names the measured one and keeps the unmeasured readings (the 341s `heuristic` result) visibly open.
- P16 applies — a failed or credential-less Claude call still reaches `LlmUnavailable` and every caller's existing heuristic fallback; the `async with` closes the client's pool on every exit, failure included.

## Deviations

none

## Dependencies

none

## Levers

- `use-existing-apis` — the SDK's async client, not a thread wrapped around its sync one.
- `environment-parity` — the e2e stall and the production stall are different causes with the same symptom; this record keeps them apart instead of fixing one and claiming both.
- `failure-mode-visibility` — the `heuristic` source after 341s is a model failure nobody was told about; measured, declared and filed.
- `guards-must-be-able-to-fail` / `test-that-cannot-fail` — both loop tests assert the slow call really ran; the hosted one is shown red first.
- `grep-for-siblings` — `generate_json` has eight call sites (seven in the API, one in ingest); fixing it at the one function covers all of them, and `refine.py`'s `asyncio.run` per call is why the client is not cached.
- `small-verified-slices` — the swallowed failure and the sync DB reads in async handlers are filed with their readings, not folded in.
- `no-redundant-artifacts` — `_anthropic_client` and its `lru_cache` import go with the sync client.
