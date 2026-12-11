# Review — pb-130-model-call-stalls-api

Design: `.agent-rfc/designs/pb-130-model-call-stalls-api.md`

**Files:** `services/api/llm.py`, `services/api/tests/test_llm_event_loop.py`
(new), `services/api/tests/test_llm_provider.py`, `docs/PRODUCT_BACKLOG.md`,
`docs/review-levers.md`, `handoff.md`,
`.agent-rfc/fixtures/knowledge_graph.json`.

`apps/web/AGENTS.md` sends a code change under `apps/web` to a guide in
`node_modules/next/dist/docs/` first. **No file under `apps/web` changes in
this commit**, so no guide applies and none is claimed.

**What this commit does and does not do.** The row asked why one model call
slowed every other request ~25x. Measured: on the e2e path the cause is
**host memory** (8 GB unified; a 3.2 GB GPU-resident model pushes the 4 GB
Docker VM into swap, and Fuseki and Postgres slow down even when queried
directly), **not** the API's event loop. That is not fixable in this
repository, and this commit does not claim to fix it. `demo-script` will still
fail on this machine. What the measurement turned up that **is** code is
production's version of the symptom. The hosted chain's Anthropic fallback held
the event loop for the whole call. It no longer does.

## Measurements (harness in the design record)

Five phases × four probes, already tabled in the design. The probe was the
deciding instrument. `GET /openapi.json` touches neither DB nor Fuseki, and it
stayed under 0.86s while `progress` reached 15.7s on the same process. Fuseki
and Postgres, queried with no API involved, reached 11.0s and 7.1s. The same
happened with ollama called directly and the API idle. Two workers took
`progress` to 59.7s. `llama-server` stayed at 19–41% of 800% CPU, swap reached
4.75 GB, and there were ~580k swap-outs in one 114s call.

The `heuristic` result, measured afterwards: `generate_json` with the route's
own 13,529-char prompt failed after **324.2s**, `Unterminated string … (char
8958)`. The reply ran out at `max_tokens=2048` because `GAP_SCHEMA` has no
`maxItems`. Filed as **PB-131**.

The production block, in-process: a 50 ms ticker beside a 2.0s fallback call
whose SDK call blocks ran **0** times.

## Pass 1 — findings: 4

Before Pass 1, the first mutation run (11 mutations) had **one survivor**, and
it changed the test's design. **S2**, a `time.sleep(0.5)` after the awaited
response in `_ollama_json`, passed, because the test counted ticks (≥10). The
awaited half of the call still produced ~25 of them. A loop held for half a
call is still a loop held. The test now measures the **longest stall**
between ticks, with the call's start and end counted as moments, and asserts
it is under half the call. All 11 were re-run against that version and all
fired. Recorded here because it is a review finding against my own first
draft.

**Finding 1 — dead test state.** `_SyncSdk.used` was counted and reset but
never asserted. Removed with its `monkeypatch` line (`no-redundant-artifacts`).

**Finding 2 — a vacuous assertion.** `assert closed == used` passes when
`used == 0`, which is exactly what `asyncio.to_thread` around the sync client
would give. And `to_thread` is the alternative the design rejects, because it
holds a default-executor thread that every `to_thread` DB read shares. Now
`(used, closed) == (1, 1)`, with a message naming the expectation. A new
source mutation, **S4** (`to_thread` around the sync client), proves the stall
assertion alone would have let it through and this one does not. The module
docstring now says plainly that the stall assertion is
implementation-agnostic and this one pins the choice, instead of claiming the
test "cannot tell which client the code chose".

**Finding 3 — an overlong docstring line** left where two paragraphs were
merged. Rewrapped.

**Finding 4 — the design's Approach B still described the tick-count test.**
Rewritten to describe the stall test, the S2 result that caused it, and the
(1, 1) pin.

Also verified in this pass, no finding:

- **`grep-for-siblings`.** `anthropic.Anthropic` appears nowhere else under
  `services/`. The eight `generate_json` call sites (six in `agents_router.py`,
  one in `gaps_router.py`, one in `refine.py`) all `await` it, so the one
  change covers all of them.
- **`refine.py:113`** runs `asyncio.run` per proposal. A per-call client in
  `async with` is correct there, and a cached one would not be; that is the
  reason the cache is removed rather than kept.
- **The real SDK.** The scratch probe, run after the change, reached the real
  `AsyncAnthropic` (the module helper it used to patch was gone). It entered
  `async with`, awaited `messages.create`, and failed on auth resolution with
  `LlmUnavailable("Could not resolve authentication method…")`. So the async
  client's context manager and coroutine are real, and a credential-less
  fallback still reaches every caller's existing handling. **No live hosted
  call was made**: PB-124's rule is no billed call from a test, and this
  slice does not need one.
- **My own record's claim about siblings was wrong** and is corrected before
  commit. I first wrote that six `agents_router.py` handlers fail open the way
  `analyze` does. Read in code: five answer **502** naming the failure (`:256`,
  `:535`, `:1010`, `:1241`, `:1566`); only `:775` fails open. PB-131 and the
  design say that now.
- **A line reference.** `analyze`'s inline `get_session()` is at `:195`, not
  `:196`. Corrected in PB-132 and the design.

## Pass 2 — findings: 2

**Finding 1 — the design cited "Pass 0's mutation S2"**; there is no Pass 0.
It now reads "the first mutation run (S2, recorded in the review)".

**Finding 2 — pillar P4 still read "ticker 0"** and described the first
mutation set. It now quotes the actual red message and lists all 12.

## Pass 3 — findings: 0

Re-read the diff, both records, the backlog rows and the gate figures against
every group of `docs/review-levers.md`:

- the test fakes sit at the SDK and transport seams, not at the function
  under test;
- `monkeypatch` restores `anthropic.Anthropic`, `AsyncAnthropic`, the provider
  env var and `httpx.AsyncClient`;
- no network is contacted;
- the hosted test's OpenRouter stub fails, so it really goes through the
  fallback;
- the PB-130 row keeps the row **open** and lists the owner's options without
  choosing one;
- no budget moved, and `budgets.test.ts` is untouched;
- PB-129 is untouched.

Nothing found.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — the fix is in the one function every model call goes through, so eight call sites are covered by one change; `_anthropic_client` and its `lru_cache` import are removed rather than left beside the async path. The new test's `_stall_during` helper is local to the one file that needs it.
Group 2 · Quality / safety            [x] checked — `use-existing-apis`: the SDK's own `AsyncAnthropic`, already in the pinned `anthropic>=0.79.0` (2.20.0 resolved), no new dependency. `when-the-fallback-fails`: a credential-less or failing Claude call still raises inside `generate_json`'s try and becomes `LlmUnavailable`, verified against the real SDK. The ollama no-fallback guarantee is unchanged and `test_a_local_failure_never_falls_back_to_a_hosted_model` still proves it, its recorder now awaited the way the real function is. The key is read by the SDK from the environment (PB-119); nothing logs it.
Group 3 · Architecture / hygiene      [x] checked — `environment-parity`: the e2e stall (host memory) and the production stall (a sync SDK call in async code) are different causes with one symptom, and the records keep them apart. The PB-130 row stays OPEN with the measured cause and the owner's options; nothing claims the journey now finishes. Two findings filed, not folded in: PB-131 (gap analysis discards a reply truncated at the token cap, silently) and PB-132 (sync DB reads in async handlers). P3/P8 are gaps against PB-103, which is why this needed a probe harness and `vm_stat`.
Group 4 · Process                     [x] checked — measured before any cause was written; design before code with all 14 pillars; every path checked with `pg._any(path, pg.design_scope(text))` (and `gaps_router.py` confirmed OUT of scope, which is why PB-131 is filed, not fixed); staged by explicit path; one commit. Two claims of my own were found wrong in review and corrected before commit (the six siblings, a line number).
Group 5 · Intuitive UI                [x] n/a — no screen, no control, no web file.
Group 6 · Signal integrity            [x] checked — 12 mutations, all fired: 8 test-side, each demanding something FALSE (the provider named, the call's duration ×5, a stall below zero, the client opened/closed count, the daemon path), and 4 source-side (the sync client restored, a `time.sleep` in `_ollama_json`, `to_thread` around the sync client, a client never closed). Each confirmed by sha256 to have changed the file and restored after. The first run had a survivor (S2), and the test was redesigned because of it (Pass 1). The hosted test is red on HEAD's `llm.py`: "the event loop was held for 0.51s of a 0.51s Claude call".
Group 7 · Auth & session integrity    [x] n/a — no cookie, header, token, scope or route changes.

Tests added:           services/api/tests/test_llm_event_loop.py — two: the hosted fallback (OpenRouter down, Claude slow) does not stall the loop for more than half the call, answers as "claude", really took its duration, and opened and closed exactly one async client; the ollama path through real httpx with a slow MockTransport does not stall the loop, answers as "ollama", asked /api/chat, and really took its duration.
Mutation-checked:      yes — 12, all fired. See Group 6.
Gates run:             2026-12-12 on 99fcdd1 + this change.
                         API  uv run --with-requirements services/api/requirements.txt --with pytest -- python -m pytest services/api/tests
                              470 passed (468 before; +2)
                         Unit cd apps/web && npm test, .next/dev/types and .next-sso-required cleared first
                              254 pass, 0 fail (unchanged; no web file in this commit)
                         tsc / lint: not re-run — no file under apps/web changes, so neither count can move (38 / 14 stand)
                         ruff 0.15.20  check: All checks passed!   format --check: 175 files already formatted
                         bash .githooks/process-gate kg check: ✅ 445 files, 189 guardrails, 125 edges
                         e2e: NOT run. The measured cause is the host's memory and this commit does not change it;
                              a run would read the same failure PB-128 recorded, and the harness above is the
                              measurement this row needed.
```
