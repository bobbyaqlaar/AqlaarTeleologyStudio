---
status: active
scope:
  - services/api/gaps_router.py
  - services/api/agents_router.py
  - services/api/llm.py
  - services/api/migrations/env.py
  - services/api/tests/test_gap_reply_bounded.py
  - services/api/tests/test_step6_initiatives.py
  - docs/PRODUCT_BACKLOG.md
  - docs/PRODUCT_ARCHIVE.md
  - docs/manual-test-script.md
  - docs/UserManual.md
  - docs/review-levers.md
  - handoff.md
  - .agent-rfc/fixtures/knowledge_graph.json
---
# PB-131 — gap analysis throws away the model's whole reply, and says nothing

## Problem

PB-130 found `gaps/analyze` returning `source: heuristic` after 341s and 365s.
**Measured 2026-12-12** with the route's own prompt (`eng-9b621353`, `o2c`,
140 tasks, 13,529 chars, `prompt_eval_count` 2050), sent straight to ollama
(`qwen3:4b`, `num_predict` 2048, temperature 0) with the route's schema:

| schema | wall | `done_reason` | `eval_count` | result |
|--------|------|---------------|--------------|--------|
| `GAP_SCHEMA` as it is | 288.2s | **`length`** | **2048** (the cap) | `Unterminated string … (char 8958)`: **unparseable** |
| the same plus `"maxItems": 6` on `suggestions` | **89.6s** | `stop` | 479 | **parsed, 6 suggestions** |

`SYSTEM_PROMPT` says "at most 6 suggestions", but nothing in the schema says
it. Ollama constrains decoding to the schema, and the schema allows an array of
any length, so the model keeps writing suggestions until the token cap cuts it
off mid-string. Then:

1. `json.loads` fails, and `generate_json` raises `LlmUnavailable`;
2. `analyze`'s `except LlmUnavailable: pass` (`gaps_router.py:240`) swallows it
   with **no log line**;
3. the response says `source: "heuristic"`, which the web client never reads
   (`apps/web/lib/services/process-service.ts:177` keeps `suggestions` only).

About five minutes of model time become a heuristic-only answer, and nobody is
told.

**Two more defects in the same lines.**

- `source` mislabels the local model. `"heuristic+llm" if llm_source ==
  "openrouter" else "heuristic+llm(claude)"` reports an **ollama** answer as
  Claude's. `docs/manual-test-script.md:152` already documents
  `heuristic+ollama` for that case, so the docs and the code disagree.
- `"heuristic"` means two things. The model failed, **or** the model answered
  with zero suggestions (`if llm:` only relabels a non-empty answer).
  `ambiguous-signals`.

**The hosted chain cannot simply take the same bound.** Anthropic structured
outputs reject "complex array constraints" and `minLength`/`maxLength`, per the
SDK's own reference. `_claude_json` sends the schema dict raw through
`messages.create`, which does not strip them. The SDK ships
`anthropic.transform_schema` for this: on 2.20.0, it moves `maxItems: 6` into
`description: "{maxItems: 6}"`. As C records, it cannot take this API's
schemas.
OpenRouter receives the schema only as prompt text and enforces nothing. So a
bound in the schema is advice to two of the three providers, and the caller
has to enforce it.

**`agents_router.py:775`, initiative drafting: the same reading.**

- Its prompt says "2-5 initiatives" and `INITIATIVES_SCHEMA` has no `maxItems`.
  Its cap is `max_tokens=8192`.
- PB-128 measured it **succeeding** (206.2s, `heuristic+ollama`), so it is not
  truncating on today's data. Its bound is still only a declaration.
- Its failure path is `except LlmUnavailable: llm_source = None`, again with no
  log line.
- Its five siblings (`:256`, `:535`, `:1010`, `:1241`, `:1566`) answer 502 with
  the failure named. They are not touched.

## Approach

**A — the bound lives in one constant, and the prompt and the schema both
read it.**

- `gaps_router.MAX_GAP_SUGGESTIONS = 6`. `SYSTEM_PROMPT` interpolates it, and
  `GAP_SCHEMA["properties"]["suggestions"]["maxItems"]` is it.
- `agents_router.MAX_INITIATIVES = 5`. The prompt's "2-5" reads it, and
  `INITIATIVES_SCHEMA["properties"]["initiatives"]["maxItems"]` is it.
- **No `minItems`.** A floor would make the model invent initiatives to fill a
  quota, and an empty answer is an answer (`no fabricated counts`).

**B — the caller enforces the bound, because two providers will not.**

- `_parse_suggestions` keeps the first `MAX_GAP_SUGGESTIONS`.
- The initiative loop stops adding LLM items at `MAX_INITIATIVES`. The
  deterministic candidates are not counted: they come from scores, not from
  the model.

**C — the hosted fallback gets a schema it accepts. `llm._claude_json`** sends
a copy of the schema with `maxItems`, `minItems`, `maxLength` and `minLength`
moved into `description`, in the SDK's own `{maxItems: 6}` format. The caller's
dict is not mutated, so ollama still receives the real bound.

**This was planned as `anthropic.transform_schema`, and measurement changed
it.** The first green run failed in the Claude test with `Expected code to be
unreachable, but got: ['string', 'null']`: the SDK helper raises on a type
list. Five of this API's eight model schemas use one (`gaps_router.py:56-57`;
`agents_router.py:85, 354, 379-380, 1331-1333`). Applied in `_claude_json`, it
would have turned every one of those routes' Claude fallback into
`LlmUnavailable`. So the move is twelve lines of our own, limited to the four
length keywords, and the test pins that `["string", "null"]` still reaches
Claude unchanged.

**No live hosted call** is made (PB-124: no billed call from a test). The
review says what that leaves unproven.

**D — a failed model call is logged, and `source` has one meaning per value.**

- `analyze` and `draft_initiatives` log `logger.warning` with the route, the
  engagement, the stream (for gaps) and the exception text when
  `generate_json` raises `LlmUnavailable`. The heuristic fallback itself is
  kept: that is the route's documented contract.
- `analyze`'s `source`, after a call that **answered**, is labelled by who
  answered, even with zero suggestions:
  - `openrouter` → `heuristic+llm`;
  - `claude` → `heuristic+llm(claude)`;
  - `ollama` → `heuristic+ollama`.
  The two hosted strings stay as `docs/UserManual.md:374` publishes them, and
  ollama gets the string the manual test script already documents. So
  `heuristic` alone now means only one thing: the model produced nothing
  usable.

**E — startup must not switch the API's loggers off. Scope widened, before the
edit.** The first full-suite run failed both log tests, which pass alone. The
cause, measured in-process:

- `main.lifespan` → `db.init_db()` → alembic → `services/api/migrations/env.py:22`
  calls `fileConfig(config.config_file_name)`;
- that call uses the default `disable_existing_loggers=True`;
- after `init_db()`, **40 loggers** read `disabled=True`, among them
  `gaps_router`, `agents_router`, `main`, `membership` and `db`.

So on a running API, every module's `logger.warning` after startup has been
silent. That includes D's new lines, which would have been a declaration with
nothing behind it.

Fix: `fileConfig(..., disable_existing_loggers=False)`, keeping alembic's own
handler and levels. A test runs `init_db()` and asserts the two routers'
loggers are still enabled.

### Not done

- **The screen still does not show that the model failed.** The web client
  drops `source`. Surfacing it is a web slice, with a component, a state and
  copy, and it needs its own record. Filed as **PB-133**.
- **`max_tokens`** is not raised. That would make a runaway reply cost more,
  not end it.
- **PB-132, PB-129 and the 502 siblings** are untouched.

## Pillars

- P1 applies — this record, written after the two-schema measurement above and before any code; every path checked with `pg._any(path, pg.design_scope(text))`.
- P2 applies — no new dependency. The bounds are two module constants read by the prompt, the schema and the parser. The hosted-schema copy is a small function in `llm.py`, because the SDK's `transform_schema` raises on this API's type lists (measured; see C).
- P3 gap — PB-103. A truncated reply was invisible until PB-130 rebuilt the prompt by hand; with a span per model call, `done_reason: length` would have been on the trace. This change adds a log line, not a span.
- P4 applies — tests written to fail first, both readings recorded; every assertion mutated to demand something false, plus source-side mutations (the bound removed from the schema, the slice removed, the transform removed, the log removed, the label reverted), each confirmed by hash.
- P7 applies — Python 3.12; `ruff check`/`ruff format --check` at the CI pin; the prompts stay brace-free literals so formatting them cannot misread a `{`.
- P8 gap — PB-103: a warning log line is not a span or a metric; the CLAUDE.md span requirement stays unmet on this path.
- P9 n/a — no orchestration.
- P10 applies — routing unchanged; the hosted path now receives a schema Anthropic structured outputs accept, so adding a bound cannot turn the Claude fallback into a 400.
- P11 applies — the model's reply is untrusted output: it is now length-bounded by the caller before it is persisted (initiatives) or returned (gaps), on top of the existing per-item normalisation.
- P12 n/a — no credential read or written; the log line carries the exception text, which for these paths names the model and URL, never a key (`LlmUnavailable` messages are built from `OLLAMA_MODEL`, the daemon URL and the underlying error).
- P13 applies — the bound is asserted where it is enforced: a reply of 9 suggestions / 7 initiatives must come back cut, and the schema-and-prompt test parses both from the same constant, so changing one alone fails.
- P14 n/a — no fixture or golden stale; the manual-test-script and UserManual lines are corrected to the labels the code emits.
- P15 applies — `heuristic` stops meaning both "failed" and "answered with nothing", and an ollama answer stops being labelled Claude's.
- P16 applies — the startup fix (E) is what lets any of the API's existing failure warnings be seen after boot; on failure control still reaches the heuristic suggestions / deterministic candidates, as before, and now leaves a log line saying why.

## Deviations

none

## Dependencies

none

## Levers

- `failure-mode-visibility` — the swallowed failure now logs, with the cause.
- `failure-is-not-a-result` / `ambiguous-signals` — `heuristic` has one meaning; the screen half is PB-133.
- `declared-vs-enforced` — "at most 6" and "2-5" were declarations in prose; the schema now carries them and the caller enforces them.
- `single-source-of-truth` — one constant per bound, read by prompt, schema and parser.
- `docs-match-behaviour` — `heuristic+ollama` was documented and not emitted.
- `environment-parity` — the hosted schema is transformed, so the same bound works on all three providers.
- `use-existing-apis` — `anthropic.transform_schema` was the first choice and was measured unable to take five of this API's schemas; the replacement keeps the SDK's description format and handles only the four keywords.
- `grep-for-siblings` — the seven `generate_json` callers read: two fail open (both fixed here), five answer 502 (unchanged).
