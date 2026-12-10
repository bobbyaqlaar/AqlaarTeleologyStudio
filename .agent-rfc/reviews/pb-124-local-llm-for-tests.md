# Review — pb-124-local-llm-for-tests

Design: `.agent-rfc/designs/pb-124-local-llm-for-tests.md`

**Files:** `services/api/llm.py`, `services/api/tests/conftest.py`,
`services/api/tests/test_llm_provider.py` (new),
`apps/web/config/endpoints.json`, `apps/web/playwright.config.ts`,
`.env.example`, `.github/workflows/ci-python-fastapi.yml`,
`.agent-rfc/fixtures/knowledge_graph.json`, `docs/PRODUCT_BACKLOG.md`.

No Next.js guide was read and none applies: the only TypeScript change is two
string entries in `playwright.config.ts`'s `webServer[].env`, which is
Playwright's own configuration and not a Next.js API.

## Pass 1 — findings: 3

The provider itself, and three defects — two in my own tests, one in my own
mutation method.

**The premise, checked rather than assumed.** `OPENROUTER_API_KEY` (73 chars)
and `ANTHROPIC_API_KEY` (108 chars) are both set in this machine's `.env`, read
by name and never printed, and `conftest.py:30` loads that file into the pytest
suite. So the suite had working credentials for two hosted, closed-weights
services, and `generate_json` would have used them for any module that did not
monkeypatch it. Four modules do; nothing made the rest safe. The e2e surface is
where it actually happened, and the record of it is already in this repository:
plan S14's Pass 12 quotes the app reporting *"Your credit balance is too low to
access the Anthropic API."*

**But no test *depends* on a hosted call**, which is worth knowing before
changing CI. Measured: with both keys emptied,
`OPENROUTER_API_KEY= ANTHROPIC_API_KEY= … pytest services/api/tests` reads
**438 passed**, the same as with them set. The suites risk a hosted call; they
do not need one.

### Finding 1 — my async tests used a plugin the repo deliberately does not use

The first draft marked four tests `@pytest.mark.anyio` and ran them under
anyio's pytest plugin, which meant adding `--with anyio` to the command. That is
a new test dependency, and this design's `## Dependencies` says **none**.
`services/api/tests/test_evidence_salesforce.py:76` says it outright — *"The
repo runs async code in tests with asyncio.run, not a plugin"* — and
`test_membership.py:182`, `test_health.py:75`, `test_ontology_shacl.py:67` and
`test_step3_data_model.py:84` all do the same. Rewritten to `asyncio.run`;
nothing is added to the command the levers doc lists.

### Finding 2 — two of my own assertions were wrong, and said so

Both caught by running the suite rather than by reading it.

- `test_the_conftest_overrides_a_dotenv_that_says_otherwise` set
  `OTS_LLM_PROVIDER=openrouter` and asserted `provider() == "openrouter"`.
  `provider()` returns `"hosted"` for anything that is not exactly `"ollama"` —
  which is the design's own rule, so the test was wrong and the code was right.
  Rewritten to assert the rule it meant: a near-miss (`"Ollama"`) selects
  **hosted**, and only the exact string opts in.
- `test_ci_selects_the_local_provider_for_pytest` selected workflow steps whose
  `run` merely *mentions* pytest, which matched **Install dependencies**
  (`ci-python-fastapi.yml:72-73` pip-installs it) and demanded the variable on a
  step where it means nothing. Narrowed to `python -m pytest`, and pinned to
  exactly one such step so the filter cannot silently match none.

### Finding 3 — the first mutation batch proved nothing, and reported FIRED-free

All 27 test-side mutations in the first batch **SURVIVED**, and for a moment
that reads as 27 vacuous assertions. It was not: the mutations were wrong. Each
one *weakened* its assertion — `== "ollama"` became `in {"ollama", "hosted"}`,
`== 0` became `>= 0`, `== SCHEMA` became `"format" in body`. A weakened
assertion passing is not evidence of anything; of course it passes.

A mutation of an assertion must make it demand something **false**, so a binding
assertion must fail. Rewritten that way — `== "ollama"` → `== "hosted"`,
`calls == 0` → `calls == 1`, `/api/chat` → `/v1/chat/completions`,
`"qwen3:4b"` → `"claude-opus-4-8"` — and all 27 then fired. This is trap 11 of
the handoff in a new costume: the first batch would have been reported as "27
survived, the assertions are vacuous" by a reader who trusted the exit code, and
as "all fine" by one who did not look at all.

The eight **source-side** mutations in that first batch were correctly shaped
and did fire, and they are the ones that prove the tests catch a real
regression. They are listed below.

### Mutations — 35, all fired, none survived

Each confirmed to have changed the file (hash before → after) and restored by
hash after.

**27 assertion-side** (N01–N27), each made to demand something false: the
provider the suite selects, the `conftest` assignment being an assignment rather
than `setdefault`, the near-miss rule, the live read of the environment, the
unset default, the payload, the `source` string, both "hosted was not entered"
counts on success and on failure, the failure text, the untouched hosted chain
and its single entry, the URL path, the model, `stream: false`, the schema, both
prompts, the absence of any `Authorization`, the three URL-precedence readings,
the dual-name import, the count of webServers that select it, the single CI
pytest step, and that step's value.

**8 source-side** (N28–N35), each a regression the tests must catch:

| # | Change to the source | Caught by |
|---|---|---|
| N28 | the `provider() == "ollama"` branch never taken | the local path's source and both no-fallback tests |
| N29 | the local failure falls through to the hosted chain | `test_a_local_failure_never_falls_back_to_a_hosted_model` |
| N30 | `"stream": True` | the wire test |
| N31 | `"format": "json"` instead of the schema | the wire test |
| N32 | the daemon URL hardcoded as `http://127.0.0.1:11434` | the config-file and env-precedence tests |
| N33 | `conftest` uses `setdefault` | `test_the_conftest_overrides_a_dotenv_that_says_otherwise` |
| N34 | one of the two Playwright webServers left out | `test_the_e2e_webservers_select_the_local_provider` |
| N35 | the CI step's variable removed | `test_ci_selects_the_local_provider_for_pytest` |

N32 is worth a sentence: hardcoding the URL fails `test_an_environment_variable_wins_over_the_file`
**and** would fail `test_no_api_source_file_hardcodes_a_host_and_port`
(PB-118's own sweep) — the daemon's address goes in the config file rather than
onto that sweep's exemption list, so the exemption list does not grow.

### Red first, both readings

```
test_llm_provider.py against llm.py as it was    11 failed, 1 passed
                                                 (0.52s)
```

The one that passed is `test_the_hosted_chain_still_works_when_it_is_selected`,
and that is the point: it must be green on **both** sides of this change or the
change is a rewrite rather than a branch. Green after: **12 passed**.

### The live daemon, which a stubbed test cannot reach

Ollama 0.40.17, `qwen3:4b`, through the real `generate_json` with
`OTS_LLM_PROVIDER=ollama`:

```
provider: ollama | model: qwen3:4b | base: http://localhost:11434
source=ollama took=26.6s
{'suggestions': [{'taskId': 'Task_1', 'functionUnit': 'sales', ...},
                 {'taskId': 'Task_2', 'functionUnit': 'finance', ...}]}
```

Schema-valid and semantically right — sales for "Develop Sales Proposal",
finance for "Raise invoice" — against a copy of `agents_router.py`'s
`TAGS_SCHEMA` shape. Ollama's `format` constrains decoding to the schema, so
validity is the runtime's job, not the model's.

**And the no-fallback rule against a genuinely dead daemon**, not a stub:
`OTS_OLLAMA_URL=http://localhost:11999` with recorders over both hosted
functions →
`LlmUnavailable: qwen3:4b at http://localhost:11999: All connection attempts failed`,
`hosted providers entered: []`.

### Model choice, measured

Against the same schema and prompt, warm: **`qwen3:4b` 23.8s**,
`phi4-mini` 32.3s, `falcon3:3b` 45.9s, `llama3:8b-instruct-q4_K_M` did not
finish inside 300s. `qwen3:4b` is the default for that reason and is one
environment variable away from being something else. `glm-5.3:cloud` is listed
by the same daemon and was **not** considered: `:cloud` means the inference
happens on someone else's machine, which is the thing this record exists to
stop.

### Declared, not fixed

- **P3 and P10 are gaps, both PB-103.** No LLM call in this repository emits a
  span, and none routes through a gateway or a tenant `models.yaml` — framework
  3.0.0 removed the vendored `runtime/` that held one. This change adds a third
  provider to the same direct path the other two use. Instrumenting one of three
  would make the picture less true, not more.
- **The dev stack is unchanged.** A developer's own `next dev` + API still uses
  the hosted chain, because the request was about tests. `.env.example` says how
  to flip it: one commented line, no code change.
- **`OPENROUTER_URL` is still a literal** at `llm.py:37`. PB-118's sweep only
  catches `host:port`, so it never caught this one. Out of this record's scope
  and not folded in; it is a hosted endpoint this change makes the tests stop
  reaching, which is the part that mattered.

## Pass 2 — findings: 1

The e2e surface, run end to end against the local daemon. This is the pass that
cost the most and found the most, because it is the only one where the model
actually answers inside the product.

### The headline: it works, and it is slow, and the suite notices

`npx playwright test --project=chromium --workers=1`, with the dev server and
`qwen3:4b` warmed first:

| | S15's reading (hosted, failing fast) | this change (local, answering) |
|---|---|---|
| passed | 4 | **2** |
| failed | 4 | 6 |
| skipped | 2 | 2 |
| wall clock | 11.6m | **12.4m** |

Four specs are unchanged in cause (`consultant-flow` and `demo-script` on the
disabled "Bridge gaps with AI", `p0-scope-gates` 403/404, `reality-scoped-edit`
200/404 — all four declared in plan S15's Pass 14). **Two specs that passed now
fail, and they fail for two different reasons.**

**`consultant-parallel-discovery` — latency, not behaviour.** Run alone it
**passes**, in 1.5m against 22.0s at S15. In the full serial run it timed out at
`demo-recording-flow.ts:170` waiting 15s for the thesaurus `Map` button. The AI
steps that used to fail in milliseconds now take ~25s each and really run, and
the specs' waits were written against the fast failure. Nothing here is wrong
except the budget, and the budget lives in `apps/web/e2e/**`, outside this
record's seven globs.

### Finding 1 — Promote can do nothing, silently (PB-125)

`seed-promote` fails **alone as well**, so it is not latency. It reaches the
promote step, clicks, and the Demote control never appears.

What was measured rather than inferred:

- The API on the engagement that run used: **173 classes, 0 with
  `equivalentSeeds`**. The promote did not land.
- The page's single banner at failure still carried the **earlier** message,
  *"Mapped Accept and validate sales orders to thesaurus concept."* —
  `handlePromoteSeed` (`ontology-workspace.tsx:376-397`) ends in
  `showNeutralStatus("Promoted seed for …")` on success and
  `showWarningStatus(…)` on failure, so the only exit that leaves an older
  message standing is the **early return at `:377-379`**, before the try/catch,
  when `selectedClass` is falsy.
- **An absence I did not get to use.** I looked for the `seeds/promote` POST in
  the run log and found none — and then checked whether that log records
  requests at all: `grep -cE "POST /api/v1/ontology"` returns **0** for the
  whole file. The access log is not captured there, so the absence proves
  nothing and is not offered as evidence. A sweep that finds nothing because it
  is looking in the wrong place is the trap, not the result.

The probable mechanism — stated as probable, because the component was not
instrumented — is the selection being reset under the user: the load path
re-seeds `selectedClass` when it settles (`:166-175`), `primaryBeforeDraft`
lets the drafting agent settle *after* the primary load, and a draft that now
takes ~25s lands between the Map and the Promote click. A hosted model failing
in milliseconds made that window too narrow to hit; a working local model makes
it seconds wide.

It is a real product defect either way — a consultant clicks Promote, nothing
happens, and nothing says so — and it is in the same file and the same async
draft as the ontology banner collision the handoff already carries unowned.
`components/ontology/**` is **outside** this record's globs (`pg._any` → False),
so it is filed as **PB-125** and `e2e/seed-promote.spec.ts` is left **failing
rather than weakened**.

### What this pass does not claim

- No e2e spec was edited, and no timeout was raised. `apps/web/e2e/**` is
  outside these globs, and raising a wait to accommodate a 25s model is a
  decision about the suite, not about the provider.
- The model was not changed to chase the latency. `falcon3:1b` was measured for
  exactly that reason and is **not faster** on this machine (29.6s against
  `qwen3:4b`'s 23.8s, and visibly worse output — it tagged "Raise invoice" with
  `salesforce`). There is no fast-and-good local option here to switch to.
- The hosted path was not run to compare. It would have been the sharpest
  control — rerun the two specs on OpenRouter and see them pass — and it is
  exactly the billed, closed-weights call this record exists to stop, so it was
  not made. The S15 readings from earlier the same day are the comparison
  instead.

## Pass 3 — findings: 0

Re-checks and the gates.

- Finding 1 of Pass 1 (the anyio plugin): no `@pytest.mark.anyio` and no `await`
  remains in the new test; it runs under the repository's own command with
  nothing added to it.
- Finding 2 (my two wrong assertions): both rewritten to assert the rule they
  meant, and both mutation-checked (N02, N03, N04, N26, N27).
- Finding 3 (the vacuous first mutation batch): all 27 re-run with false
  expectations; all 27 fired.
- Finding 1 of Pass 2 is filed as PB-125 and is not fixed here.

```
API suite (Postgres 5434 + Fuseki 3030)            450 passed (438 at 63ac173)
services/ingest/industry_agent/tests                 6 passed — the OTHER import
  path for llm.py, which a module-level `from endpoints import ...` would have
  broken; test_llm_is_importable_under_both_of_its_names pins it too
ci-web.yml's three steps, both dirs cleared first:
  Unit (npm test)                 222 pass, 0 fail   exit 0
  Type errors do not increase     38  / baseline 38  exit 0
  Lint errors do not increase     14  / baseline 543 exit 0
ruff==0.15.20   check .          → All checks passed!
                format --check . → 172 files already formatted
                (llm.py formatted BY NAME after --check named it)
PB-118's own sweep: test_endpoints_config.py passes with services.ollama.url
  added — the daemon's address is in the config file, not on the exemption list
bash .githooks/process-gate kg check  — in the commit
npx playwright test --project=chromium --workers=1   2 passed, 6 failed, 2 skipped
  consultant-parallel-discovery alone: PASSES (1.5m)
  seed-promote alone: FAILS at the promote step — PB-125
scope, checked with the gate's own matcher and not fnmatch:
  pg._any(path, pg.design_scope(text)) → IN for all seven paths this record
  touches; OUT for apps/web/e2e/** and apps/web/components/ontology/**, neither
  of which is touched
```

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — provider choice stays in llm.py, the one module that already owned it; no caller learns a provider's name and the eleven call sites are untouched. The daemon URL goes through endpoints.py's existing endpoint_from_env_or rather than a second resolver, and the model id follows OPENROUTER_MODEL's existing shape.
Group 2 · Quality / safety            [x] checked — the change removes a capability rather than adding one: under this provider the hosted functions are unreachable, proved by recorders over both and by a genuinely dead daemon. No credential is added, none is sent to the daemon, and the two hosted keys are read in exactly the places they were.
Group 3 · Architecture / hygiene      [x] checked — three items surfaced and declared rather than folded in: PB-125 (Promote can do nothing, silently), the e2e suite's waits being written against a fast failure (apps/web/e2e/**, outside these globs), and OPENROUTER_URL still being a literal that PB-118's host:port sweep was never able to catch. P3 and P10 are recorded as gaps against PB-103 rather than answered with a half-measure.
Group 4 · Process                     [x] checked — design before code, every pillar answered, both records in the commit, and the one thing the plan did not foresee — that making the LLM work would break two green specs — reported with its measurement instead of being smoothed over.
Group 5 · Intuitive UI                [x] n/a — no screen and no control changes. The only user-visible difference is which model answers, and that is named in the payload's `source`.
Group 6 · Signal integrity            [x] checked — 35 mutations, all fired, none survived, each confirmed to have changed the file first and restored by hash. The first batch of 27 was WRONG and is recorded as Pass 1's Finding 3: weakening an assertion and watching it pass proves nothing, and all 27 were redone to demand something false. One candidate piece of evidence was discarded for the same reason — the missing promote POST in a log that records no requests at all.
Group 7 · Auth & session integrity    [x] n/a — no cookie, header, session, scope or auth path is touched. The local daemon takes no credential and is given none.

Tests added:           services/api/tests/test_llm_provider.py — twelve: the suite's own provider, the conftest assignment, the near-miss rule, the unset default, the local answer and its `source`, the no-fallback guarantee twice over, the untouched hosted chain, the wire the daemon is actually sent, the URL's env-then-file precedence, and the dual-name import.
Mutation-checked:      yes — 35. 27 assertion-side, each made to demand something FALSE; 8 source-side, each a regression the tests must catch (the branch removed, the fallback restored, streaming on, the schema dropped, the URL hardcoded, conftest's setdefault, a webServer left out, the CI step left out).
Gates run:             2026-12-10 on 63ac173 + this change.
                       API suite (Postgres 5434 + Fuseki 3030)            450 passed (438 before)
                       services/ingest/industry_agent/tests                 6 passed — llm.py's OTHER
                         import path, which a module-level `from endpoints import ...` would break
                       ci-web.yml's three steps, extracted from the workflow, with BOTH
                       .next/dev/types and .next-sso-required cleared first:
                         Unit (npm test)                 222 pass, 0 fail   exit 0
                         Type errors do not increase     38  / baseline 38  exit 0
                         Lint errors do not increase     14  / baseline 543 exit 0
                       ruff==0.15.20:  ruff check . → All checks passed!
                                       ruff format --check . → 172 files already formatted, after
                                       llm.py was formatted BY NAME
                       PB-118's sweep (test_endpoints_config.py) passes with services.ollama.url
                         added: the daemon's address is in the config file, not on the exemption list
                       bash .githooks/process-gate kg check                 in this commit
                       npx playwright test --project=chromium --workers=1
                         2 passed, 6 failed, 2 skipped (12.4m) — against 4 passed at S15. The two
                         that changed: consultant-parallel-discovery passes ALONE (1.5m, latency),
                         seed-promote fails alone too and is PB-125.
                       live daemon: ollama 0.40.17, qwen3:4b, through the real generate_json —
                         source=ollama in 26.6s, schema-valid; and against a dead daemon,
                         LlmUnavailable with both hosted recorders at 0.
Fixtures re-pinned:    .agent-rfc/fixtures/knowledge_graph.json — one new tracked file. apps/web/ci-baseline.json unchanged: tsc 38, eslint 14 against a committed 543 that PB-120 owns.
Not done, declared:    PB-125 — the silent Promote, in components/ontology/**, outside these globs.
                       The e2e waits, in apps/web/e2e/**, outside these globs. consultant-parallel-discovery passes alone and fails in the full run on a 15s budget written against an instant failure.
                       PB-103 — no LLM call emits a span and none routes through a gateway or tenant models.yaml. P3 and P10 are gaps.
                       OPENROUTER_URL is still a literal at llm.py:37; PB-118's sweep only catches host:port.
                       The dev stack still uses the hosted chain. The request was about tests; .env.example says how to flip it.
Known red, declared:   e2e seed-promote — PB-125, left failing rather than weakened.
                       e2e consultant-parallel-discovery in a full serial run — latency; passes alone.
                       The four specs plan S15's Pass 14 already names, unchanged in cause by this record.
GitHub Actions:        still has executed nothing on this main; unpushed.
```
