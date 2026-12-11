# Review — pb-131-gap-reply-discarded

Design: `.agent-rfc/designs/pb-131-gap-reply-discarded.md`

**Files:** `services/api/gaps_router.py`, `services/api/agents_router.py`,
`services/api/llm.py`, `services/api/migrations/env.py`,
`services/api/tests/test_gap_reply_bounded.py` (new),
`services/api/tests/test_step6_initiatives.py`, `docs/PRODUCT_BACKLOG.md`,
`docs/PRODUCT_ARCHIVE.md`, `docs/UserManual.md`, `docs/manual-test-script.md`,
`docs/review-levers.md`, `handoff.md`,
`.agent-rfc/fixtures/knowledge_graph.json`.

`apps/web/AGENTS.md` sends a code change under `apps/web` to a guide in
`node_modules/next/dist/docs/` first. **No file under `apps/web` changes in
this commit**, so no guide applies and none is claimed. The web half is PB-133.

**Scope widened once, before the edit, and here is why.** The first full-suite
run failed both new log tests, which pass alone. Measured in-process: after
`db.init_db()`, which `main.lifespan` runs, **40 loggers** read `disabled=True`,
among them `gaps_router`, `agents_router`, `main`, `membership` and `db`. The
cause is `migrations/env.py:22`, which calls `fileConfig` with the default
`disable_existing_loggers=True`. Without fixing that, this slice's new warnings
would be silent on a running API. `services/api/migrations/env.py` was added to
the record (approach E) before it was edited.

## Measurements

| what | before | after |
|------|--------|-------|
| ollama, route's own 140-task prompt, schema as it was | `length`, 2048 tokens, 288.2s, **unparseable** | — |
| the same with `maxItems: 6` | — | `stop`, 479 tokens, 89.6s, **6 parsed** |
| live `POST gaps/eng-9b621353/o2c/analyze`, single worker | 341s and 365s, `source: heuristic` (PB-130) | **81.1s**, `source: heuristic+ollama`, **6 model suggestions**, no fallback log line |
| loggers disabled after API startup | **40** | `gaps_router`, `agents_router` enabled (asserted) |

**Quality, stated rather than hidden.** All six live suggestions are the same
templated remark, "'<step>' has no associated ontology class". This
engagement's graph returned 0 classes, and that is what a 4B model makes of
it. This change makes the reply arrive and be kept; it does not make it good.

## Pass 1 — findings: 3

Two of these were found by the build itself before Pass 1, and are recorded
here because each changed the design.

**Finding 1 — the planned SDK helper cannot take this API's schemas.**
`anthropic.transform_schema` raised `Expected code to be unreachable, but got:
['string', 'null']` in the first green run. Five of the eight model schemas use
a type list (`gaps_router.py:56-57`; `agents_router.py:85, 354, 379-380,
1331-1333`). Applied in `_claude_json`, it would have broken those routes'
Claude fallback. It was replaced by a twelve-line move of the four length
keywords into `description`, in the SDK's format. The test now pins that
`["string", "null"]` reaches Claude unchanged, and source mutation S8 (swap
`transform_schema` back in) fires. Design approach C rewritten.

**Finding 2 — my own first assertion was wrong.** `"maxItems" not in
json.dumps(schema)` failed on correct code, because the description text
`{maxItems: 6}` contains the word. It now walks the schema's **keys**.

**Finding 3 — a field named like a keyword would have been eaten.**
`_length_bounds_as_descriptions` treated every dict as a schema, including a
`properties` map, so a field *called* `maxItems` or `maxLength` would have been
removed. None of the eight schemas has one today. It now recurses into a
`properties` map's values without treating its keys as keywords.
`test_a_field_named_like_a_keyword_is_left_alone` checks that, and S15 (the
special case removed) fires.

Also verified in this pass, no finding:

- **The caps count kept items, not raw ones.** The initiative cap is checked
  against `llm_items`, after normalisation and dedupe, so invalid or duplicate
  model rows do not use up the bound.
- **Untrusted text in logs.** The logged exception is `LlmUnavailable`'s
  message: model, daemon URL and the parse or HTTP error. No prompt text and no
  model output. A `JSONDecodeError` message carries a position, not content.
- **OpenRouter** now sees `maxItems: 6` in the schema it receives as prompt
  text. That is advice, and the caller enforces the bound.
- **The `alembic` CLI** is also affected by `disable_existing_loggers=False`:
  loggers it used to disable stay on. That is harmless and correct.
- **The prompts** were brace-free before becoming f-strings: 0 braces counted
  in both.

## Pass 2 — findings: 1

**Finding 1 — the counts in four records were stale after Pass 1 added a
test.** They said 482 and 35 mutations. `docs/review-levers.md`, `handoff.md`,
`docs/PRODUCT_ARCHIVE.md` and this record now carry the final full-suite
reading and 39.

## Pass 3 — findings: 0

Re-read the full diff, both records, PB-133, the archive row and the two manual
lines against every group of `docs/review-levers.md`:

- the published hosted labels are unchanged;
- `heuristic+ollama` matches `docs/manual-test-script.md:152`, which already
  documented it;
- no `minItems` floor was added;
- `max_tokens` was not raised;
- the five 502 siblings, PB-129, PB-130's budgets and PB-132 are untouched;
- PB-133 names the screen half and does not claim it.

Nothing found.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — one constant per bound (MAX_GAP_SUGGESTIONS, MAX_INITIATIVES), each read by its prompt, its schema and its parser/route; a test parses prompt and schema from the same constant. One source-label map replaces an if/else that had already gone wrong. The hosted-schema move is one function in llm.py, used by the one function that talks to Claude.
Group 2 · Quality / safety            [x] checked — `use-existing-apis` was attempted first and measured unable (transform_schema raises on type lists), recorded with the error. `when-the-fallback-fails`: both routes still reach their heuristic results on failure, now with a warning that names the cause; the hosted fallback receives a schema it accepts, and a nullable field still reaches it as before. The model's reply is bounded by the caller before it is returned or persisted.
Group 3 · Architecture / hygiene      [x] checked — `docs-match-behaviour`: the code now emits the `heuristic+ollama` the manual test script documented, and UserManual §12.1 says what plain `heuristic` means and where to look. `declared-vs-enforced`: "at most 6" and "2-5" are now in the schemas and enforced by the callers. Scope widened once, before the edit, with the measurement. PB-131 archived with evidence; PB-133 opened for the screen half.
Group 4 · Process                     [x] checked — measured before designing (two schemas, same prompt, done_reason and eval_count); design before code with all 14 pillars; every path checked with pg._any(path, pg.design_scope(text)); env.py added to the scope BEFORE editing; staged by explicit path; one commit.
Group 5 · Intuitive UI                [x] n/a — no screen changes. The UI gap this exposes is filed as PB-133 rather than claimed.
Group 6 · Signal integrity            [x] checked — 39 mutations, all fired: 24 test-side, each demanding something false, and 15 source-side (bound removed from each schema, the prompt stating a different number, each cap removed, the ollama label reverted, an empty answer labelled a failure, each log line downgraded to debug, the raw schema and transform_schema each sent to Claude, the mover mutating its input, the properties special case removed, and alembic's default restored). Each confirmed by sha256 to have changed the file and restored after. Red readings recorded: five tests failed by assertion on the defect they name; four by AttributeError because the constant did not exist yet, and those four are proved by their mutations instead. The startup test was red on the defect ("gaps_router's logger is disabled after startup").
Group 7 · Auth & session integrity    [x] n/a — no cookie, header, token, scope or route-access change.

Tests added:           services/api/tests/test_gap_reply_bounded.py — ten: schema and prompt share the bound; a 9-suggestion reply is cut to 6 through the route; each provider's label (3 cases); an empty answer is still the model's; a failure is logged with cause, engagement and stream and labelled plain heuristic with the heuristics kept; the Claude fallback gets no maxItems key, gets the bound as a description, keeps a ["string","null"] type list, and the caller's schema is unmutated; a field named maxItems survives; startup leaves both routers' loggers enabled.
                       services/api/tests/test_step6_initiatives.py — three: schema and prompt share the upper bound with no floor; a 7-initiative reply keeps the first 5; a failure is logged with cause and engagement.
Mutation-checked:      yes — 39, all fired. See Group 6.
Gates run:             2026-12-12 on e4b7538 + this change.
                         API  uv run --with-requirements services/api/requirements.txt --with pytest -- python -m pytest services/api/tests
                              483 passed (470 before; +13)
                         Unit cd apps/web && npm test, .next/dev/types and .next-sso-required cleared first
                              254 pass, 0 fail (unchanged; no web file in this commit)
                         tsc / lint: not re-run — no file under apps/web changes
                         ruff 0.15.20  check: All checks passed!   format --check: clean
                         bash .githooks/process-gate kg check: ✅ 446 files, 190 guardrails, 126 edges
                         live: POST gaps/eng-9b621353/o2c/analyze → 200 in 81.1s, heuristic+ollama, 6 model suggestions
                         No live hosted call was made (PB-124). What that leaves unproven: that Anthropic accepts
                         the moved-description schema. It is the SDK's own format, and every keyword left in it
                         was already being sent before this change.
```
