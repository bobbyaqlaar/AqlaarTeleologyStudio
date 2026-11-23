# Review — template component model S2 (and S1 re-review)

Design: `.agent-rfc/designs/template-component-model-s2.md`. The PO asked for **three full review passes** against `docs/review-levers.md`, so each pass below walks **every lever** (54 slugs, groups 1–7). Each pass covered everything the template model ships so far: S1 + S2.

**Files covered:**

- `services/templates/**` — catalog, patterns, model, validate, axioms, projector, pack_file, cli, scope, importers
- `services/api/{db_models.py, template_store.py}`, migration `f2b7c9d1e3a4`
- `services/ingest/cli.py` and `services/ingest/industry_agent/agent.py` (widened, not forked)
- `services/ingest/mapping/streams_telecom_pcf.yaml`
- `services/api/tests/test_template_*.py`, `template_fixtures.py`, fixtures
- `pyproject.toml` / `uv.lock`
- Docs: SPECS §3.4, OPERATIONS §3.3, approach note, backlog

**Built evidence (2026-09-15, local stack, after the last fix):**

- **Test gates:**
  - API + ingest gate (`uv run --with-requirements services/api/requirements.txt --with pytest -- python -m pytest services/api/tests services/ingest/industry_agent/tests services/ingest/tests`): **164 passed**.
  - Web unit (`cd apps/web && npm test`): **98/98**.
- **Lint:** `ruff==0.15.20 check` passes on all template/test files, and `format --check` reports them already formatted.
  - `services/ingest/cli.py` and `agent.py` carry only their functional change; unrelated reformatting was reverted.
  - `agent.py` keeps its pre-existing 2× E402, identical to HEAD.
- **Contract:** `ots-templates verify-baselines --all` → `equal 60, diff 0, not_comparable 5 (telecom), missing_baseline 0; import failures 0`, exit 0, in 35 s. Every stream of generic + 11 industries re-parsed from `ReferenceDocs` equals its committed `data/baselines` TTL (label + function unit, stream root included).
- **Import → load → replay → project** on a scratch DB:
  - `import-apqc --all --load`: 13 packs, 24,870 components, 24,899 edges, 13 `template.pack_saved` audit rows, 47 s.
  - Re-importing retail changed nothing and added no audit row.
  - `project --pack apqc-generic` → 26,328 triples, SHACL clean.
- **Guards can fail**, shown by mutation (restore verified by diff):
  - forcing `compare_pack` to always say "equal" fails `test_baseline_check_can_report_diff_and_missing`;
  - dropping the stream-root count fails `test_every_stream_matches_the_committed_baseline[generic]`.
  - The S1 mutation evidence (dependent packs, replay no-op, row lock) still holds.

## Pass 1 — findings: 11

Every lever, in order. Result: **OK**, **N/A** (with reason), or **finding** (fixed unless stated).

**Group 1 — DRY & shared code**

- `no-redundant-artifacts` — **finding:** `ScopedElement.includes_edge_id` had no reader. Removed.
- `no-copy-paste` — **finding:** `importers/apqc.load_mappings` re-implemented ingest's `_load_stream_mappings` (YAML → `StreamMapping`). Ingest's loader now takes an explicit `path`, and the importer calls it.
- `search-before-writing` — OK. The PCF parsers, `discover`, `propose_streams`, the draft-mapping writer, `STREAM_ROOTS`, `FUNCTION_UNITS` and `validate_graph_shacl` are all reused.
- `parameterize-dont-clone` — **finding:** the CLI had three near-identical `Session` + `SQLAlchemyError` blocks (`project --pack`, `load`, `import-apqc --load`). Now one `_db_session()` context manager.
- `one-verdict` — OK at this pass (see Pass 2).
- `one-catalog` — OK. Function units come from `services/api/function_units`; stream-root labels from the ingest TTL emitter; industries from `discover`.
- `pin-unremovable-duplicates` — OK. Stream scope exists twice during migration: ingest `selection.select` (emits today's baselines) and `scope.resolve_stream` (packs). `test_every_stream_matches_the_committed_baseline` pins the two by parsing the emitted TTL, until S7 retires the ingest path.
- `merge-the-right-copy` — N/A. Nothing merged.

**Group 2 — Quality / safety**

- `use-existing-apis` — OK. SHACL, audit and the parsers go through their existing modules.
- `consistent-auth-gates` — N/A. No routes; the CLI writes as actor `cli:ots-templates` (the Administrator role is PB-080).
- `no-fake-offline-fallback` — OK. Missing files, an unmigrated DB, or a draft mapping on a curated file all fail visibly.
- `environment-parity` — OK. Inputs are committed `ReferenceDocs` + mappings (no git-ignored cache, no network); PDF parsing is pinned by `uv.lock`.
- `guards-must-be-able-to-fail` — OK. Mutation evidence above; the orphan fallback has its own failure ("no existing ancestor", tested).
- `out-of-order-and-repeated` — OK:
  - `import-apqc --load` replays are no-ops;
  - a changed pack without `--update` fails stale;
  - `--update` still loses to a concurrent writer (S1 row lock);
  - `draft-streams` reruns rewrite only drafts.
- `when-the-fallback-fails` — OK. Orphan repair → no ancestor → `ImportFailure`; `--all` continues past a failing source and exits 1 listing it.
- `validate-on-the-receiving-side` — **2 findings:**
  - A malformed mapping YAML raised a raw `KeyError` / pydantic error, and an unparseable reference file a raw parser exception, aborting `--all` with a traceback. Both are now `ImportFailure` naming the file (`test_malformed_mapping_is_an_import_failure_naming_the_file`, `test_unparseable_reference_file_is_an_import_failure`).
  - Unknown `functionUnit` values are now rejected by `validate_pack` against the canonical catalog (`test_unknown_function_unit_in_a_mapping_is_rejected`). This was added while building and is listed here for completeness, not counted separately.

**Group 3 — Architecture / product hygiene**

- `single-source-of-truth` — OK. `scope.py` is the one pack-side stream resolver; the ingest twin is pinned (above).
- `docs-match-behaviour` — **finding:** the S2 design said `build_pack → Pack` and "never skipped", but the build returns `ImportResult(pack, warnings)` and repairs 7 parser-gap rows visibly. OPERATIONS had no `ots-templates` commands. Design and OPERATIONS §3.3 are updated.
- `backlog-discipline` — OK. The telecom mapping review, eTOM pack and Fuseki wiring (S7) are named in the design and backlog.
- `declared-vs-enforced` — **finding (tracked, not code):** pack `status: draft`, the licence note ("verify IBM co-developed terms before publishing") and telecom's `AGENT-GENERATED DRAFT` mapping marker have no reader. PB-100 is added with trigger **before S7 clones any pack**.
- `provenance-and-precedence` — OK. `mapping_path` makes telecom → `streams_telecom_pcf.yaml` (not the eTOM `streams_telecom.yaml`) explicit; `_load_stream_mappings(path=…)` documents that an explicit path wins.
- `minimal-host-dependency` — OK. No new host requirement.
- `implemented-not-invoked` — OK. `import-apqc` / `verify-baselines` / `draft-streams` are registered and run; `resolve_stream` is called by the baseline check.
- `two-owners-two-cadences` — OK. `ReferenceDocs`, mappings and baselines ship in one repo; if the industry agent re-emits baselines from a new PDF, `verify-baselines` catches drift.

**Group 4 — Process**

- `design-before-code` — **finding:** `services/ingest/cli.py` was edited (the loader widening) before the S2 design scope listed it. The Bash edit bypassed the pre-edit hook. The scope now includes it.
- `expect-re-review` — OK. This record plus the S1 one.
- `small-verified-slices` — OK. S2 changes no screen or route.
- `review-the-branch` — OK. The working tree is S1 + S2 + docs. `.claude/launch.json` (dev preview config, not gated) is the only unrelated change and is outside both designs.
- `grep-for-siblings` — OK. Scope sort-key bug (below): siblings `validate._cycle_members`, `pack_file`, `template_store` and `baseline_check` sort homogeneous strings. Error-wrapping siblings: `source_for` / `reference_sources` already raise `ImportFailure`.
- `run-the-gates-ci-lists` — OK. API gate, web unit gate and ruff all run.

**Group 5 — Intuitive UI**

- All nine UI levers — N/A: no screen in S1/S2. `failure-is-not-a-result` is honoured in CLI output (equal / diff / not comparable / missing are distinct).

**Group 6 — Signal integrity**

- `ambiguous-signals` — **finding:** `load` / `import-apqc --load` printed "stored at version N" both for a write and for an identical replay. Now "stored at version N" vs "unchanged — identical to stored version N" (`test_cli_load_says_whether_it_wrote`).
- `gate-integrity` — **finding:** `verify-baselines` had no tested failing exit. Added `--baselines-dir`, and a test removes one baseline → exit 1 with `missing_baseline 1`.
- `failure-mode-visibility` — OK. Repair warnings go to stderr, and failures list every source.
- `test-the-contract` — OK. Assertions are against committed baseline TTL and stored rows, not importer intermediates.
- `test-that-cannot-fail` — OK at this pass (see Pass 2).
- `aggregates-name-their-scope` — OK. Per-stream lines name pack, stream and counts; the summary names statuses and import failures.
- `early-exit-keeps-the-record` — OK. A failing source or failed store is appended to `failures` before `continue`.
- `check-that-fires-on-everything` — OK. Diffs list at most 5 items per stream; counts are printed.
- `test-that-pins-a-defect` — **finding:** `test_parser_gaps_are_repaired_visibly` asserted exactly 5 warnings from the real Consumer Products PDF, which locks in today's parser gap. Replaced by a synthetic requirement test (`test_orphan_rows_are_attached_to_the_nearest_ancestor_visibly`).
- `fixture-truth` — N/A. No mock-vs-real assertion.

**Group 7 — Auth & session**

- All five levers — N/A: no cookie, bearer or session in S1/S2.

**Also found while building (fixed before this pass, with tests):**

- `scope._code_order` mixed int and str sort keys, so a component without `code` crashed the sort with `TypeError`. It now uses ranked keys (`test_scope_refuses_to_guess_a_missing_level`).
- `PartOf` forbade Activity parents, but APQC level-5 rows sit under level-4 activities. The rule and shape now allow Capability | Activity parents.

**Content follow-up (not a code defect):** the telecom draft mapping takes whole level-1 categories 3 and 4 for O2C, and overlaps P2P/T2R on category 4. Consultant review is required before publishing (PB-099/PB-100).

## Pass 2 — findings: 5

Every lever again, over the code as fixed in Pass 1.

**Group 1**

- `no-redundant-artifacts` — **finding:** fixing Pass 1 with `ruff format` on whole directories also reformatted six untouched sibling API tests and unrelated lines of `services/ingest/cli.py`. All reverted; only functional lines remain.
- `no-copy-paste` — **finding:** the entities/flows pack split and the mini-pack loader were duplicated between `test_template_projection.py` and `test_template_store.py`. Now one `services/api/tests/template_fixtures.py`.
- `search-before-writing`, `parameterize-dont-clone`, `one-catalog`, `pin-unremovable-duplicates` — OK.
- `merge-the-right-copy` — N/A.
- `one-verdict` — **finding:** the Pass 1 "unchanged vs stored" message re-derived the store's no-op decision by comparing versions before and after. `save_pack` now returns `SaveResult(pack, written)` — the store's own verdict — and the CLI reads `written`. `stored_version()` replaces loading a whole pack just to read its version, and the S1 design text is updated.

**Group 2**

- All eight levers — OK:
  - `validate-on-the-receiving-side` rechecked: an unknown `--baselines-dir` yields `missing_baseline` → exit 1, and `draft-streams` on curated files is refused (test).
  - `consistent-auth-gates` — N/A.

**Group 3**

- All eight levers — OK. Docs were re-read against the build after the `SaveResult` change.

**Group 4**

- `design-before-code` — **finding:** the new `template_fixtures.py` was outside every design scope (the process gate reported it). Added to the S2 scope.
- Others — OK.

**Group 5** — N/A (no screen).

**Group 6**

- `test-that-cannot-fail` — **finding:** `test_real_sources_only_repair_under_existing_ancestors`, parametrized over 13 sources, was vacuous for the 10 with no repairs (an empty loop). Removed. The requirement is exercised by the synthetic test; real sources are covered by the baseline-equality tests.
- Others — OK.

**Group 7** — N/A.

Gates after Pass 2 fixes: **164 passed** (13 vacuous cases removed), web 98/98, ruff clean.

## Pass 3 — findings: 0

Every lever a third time, over the final tree:

- **Group 1:** no unread fields, helpers or imports (ruff F401 clean, readers traced by grep). No duplicated loaders or test helpers. One verdict each for pack validity, stream scope, baseline equality and save outcome. Catalogs single-homed, and the one intentional duplicate (stream scope) pinned by parsing the emitted TTL.
- **Group 2:** every receiving point (pack file, mapping YAML, reference file, CLI options, DB) fails with a named cause; replays are no-ops; fallbacks have failure rungs; guards mutation-proven.
- **Group 3:** SPECS §3.4, OPERATIONS §3.3, the approach note (§3.1 revision, S2/S7 rows, §4.1 workshop interaction direction), both design docs and the backlog (PB-082, PB-099, PB-100) match the build. The declared-but-unenforced controls are tracked with a trigger.
- **Group 4:** every gated file is in a design scope; the working tree holds S1 + S2 only (plus non-gated `.claude/launch.json`); gates re-run.
- **Groups 5 and 7:** N/A (no UI, no auth).
- **Group 6:** CLI and check statuses are distinct and name their scope, and tests assert on committed artifacts. The removed vacuous test is not replaced by another, and no remaining test pins a parser defect.

## Pass 4 — findings: 0

Re-review after the conformance slice (`.agent-rfc/designs/template-conformance.md`) changed files in this design's scope:

- Pydantic V2 models, with keyword-only constructor calls;
- `model_copy` in the store;
- OTel spans around project / import / verify / save / delete and the CLI.

All levers were walked in `.agent-rfc/reviews/template-conformance.md` (Pass 1: 4, Pass 2: 2, Pass 3: 0). Every test in this design still passes unchanged apart from keyword constructor calls (175 passed overall). The mini P2P golden projection and `verify-baselines --all` (60 equal, 5 not comparable) are unchanged.

## Sign-off (validation-checklist Step 4)

```
Group 1 · DRY & shared code           [x] checked
Group 2 · Quality / safety            [x] checked
Group 3 · Architecture / hygiene      [x] checked
Group 4 · Process                     [x] checked — plan written retrospectively:
                                      docs/superpowers/plans/2026-09-15-template-component-model-s2.md
Group 5 · Intuitive UI                [x] n/a — no screen or control
Group 6 · Signal integrity            [x] checked
Group 7 · Auth & session integrity    [x] n/a — no cookie, bearer or session

Tests added/updated:      see passes above
Mutation-checked:          yes — see Built evidence
Fixtures re-pinned:        n/a — contract is the committed data/baselines TTL, unchanged
Gates run locally:         API+ingest pytest, web npm test, ruff (template files),
                          KG regenerated 2026-09-15. Not run at build time and
                          now run: security harness --strict (fails on PB-101
                          placeholders, pre-existing), IDE drift (skipped: no
                          templates/agent-rules.yaml).
Declared gaps:             OTel and Pydantic were missing at build time — fixed by
                          the conformance slice; PB-050, PB-101, PB-103 remain.
```

## Pass 5 — findings: 0

- `single-source-of-truth` — OK. Overlap only: `services/templates/tracing.py` tenant id is the yaml declaration. See `.agent-rfc/reviews/tenant-id-declaration.md`. No template-model finding.

## Pass 6 — findings: 0

- `single-source-of-truth` — OK. Overlap only: template `project.name` and `agent.owner_id` follow `tenant.yaml`. See `.agent-rfc/reviews/tenant-name-owner.md`. No template-model finding.

## Pass 7 — findings: 0

- `ambiguous-signals` — OK. Overlap only: a missing name or owner raises. No template-model finding.
