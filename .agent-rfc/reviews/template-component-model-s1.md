# Review — template component model S1

Design: `.agent-rfc/designs/template-component-model-s1.md`. Reviewed against
this repo's `docs/review-levers.md`, over everything S1 ships:

- `services/templates/**`
- `services/api/{db_models.py, template_store.py}`
- migration `f2b7c9d1e3a4`
- `services/api/tests/test_template_*.py` + fixtures
- `pyproject.toml` / `uv.lock`

`docs/SPECS.md`, `docs/PRODUCT_BACKLOG.md` and the approach note were updated in the same change.

**Built evidence (2026-09-15, local stack):**

- **API gate** (`uv run --with-requirements services/api/requirements.txt --with pytest -- python -m pytest services/api/tests`): **115 passed**. That is 54 existing tests (with Postgres up) plus 61 new.
- **Web unit gate** (`cd apps/web && npm test`): 98/98 — unaffected.
- **Lint:** `ruff==0.15.20 check` passes on every new/changed Python file, and `ruff format --check` passes on them. `db_models.py` was formatted before the change and still is. The repo-wide ruff failure on `main` pre-exists (PB-050).
- **Migration** on a scratch DB:
  - `alembic upgrade head` → `alembic check` reports **no drift for any `template_*` table**.
  - `downgrade e1a2b3c4d5f6` → `upgrade head` round-trips.
  - `check` does report pre-existing drift on other tables — logged as PB-098, out of S1 scope.
- **CLI end to end** on a scratch DB:
  - `ots-templates load` → version 1;
  - identical re-`load` → still version 1, no second audit row;
  - changed file without `--expected-version` → exit 1, "not written";
  - `project --pack mini-p2p` → 257 triples, isomorphic to `mini-p2p.expected.ttl`;
  - an unmigrated DB → exit 1 with a one-line "is the schema migrated?" message.
- **Guards can fail**, shown by mutation. Each guard was deliberately broken in `template_store.py`, the named test went red, and the file was restored (verified no mutation marker remains):
  - removing the dependent-pack re-validation fails `test_dependent_pack_blocks_breaking_its_dependency`;
  - removing the identical-content no-op fails `test_identical_replay_is_a_no_op`;
  - removing `with_for_update` fails `test_concurrent_save_cannot_overwrite_a_newer_version`.

## Pass 1 — findings: 16

Found while building and in the first full read. Every one is fixed, with a test unless noted.

- `validate-on-the-receiving-side` — **`ottr:none` / nested optionals.** maplib 0.20.26 emits `ottr:none` as an IRI, and passing an empty value into a nested template still emits that template's other triples (a probe produced an `owl:Restriction` with no cardinality). Patterns now use optionals only as direct triple objects; cardinality restrictions are separate instances emitted only when set. Enforced by `test_catalog_obeys_maplib_authoring_rules`, whose checker is itself proven by `test_authoring_rule_check_can_fail`. Backstopped by the `RestrictionShape` in `shapes.ttl`, exercised by `test_default_shapes_reject_a_half_restriction_from_opaque_turtle`.
- `validate-on-the-receiving-side` — **unsafe ids.** An element id with a space or `>` crashed projection inside maplib with `MaplibException`. It is now a `bad_id` issue (`ID_PATTERN`); test `bad_id:sys erp`.
- `validate-on-the-receiving-side` — **external IRIs.** An axiom `{"iri": ...}` argument wasn't checked, and `"not an iri"` crashed maplib. It now must be an absolute `http(s)`/`urn` IRI (`bad_arg`). A valid external IRI is still accepted (`test_axiom_may_reference_an_absolute_external_iri`).
- `guards-must-be-able-to-fail` — **empty required strings.** A decision edge with `condition: ""` passed validation and SHACL (the empty literal satisfies `minCount 1`). It is now `missing_arg`.
- `no-fake-offline-fallback` — **missing datatype.** A missing attribute `datatype` silently defaulted to `xsd:string` in `pack_file.py`. It is now left empty so validation reports `bad_datatype`.
- `validate-on-the-receiving-side` — **bad version.** A non-integer `version` in a pack file raised a bare `ValueError`; now `PackFileError`, which the CLI reports cleanly.
- `out-of-order-and-repeated` — **dependency cycles.** Cycles across stored packs (A→B then B→A) were not detected. The store now raises `dependency_cycle` (`test_cyclic_pack_dependencies_are_refused`).
- `validate-on-the-receiving-side` — **id collisions across packs.** Element ids are primary keys across all packs, so reusing another pack's id would fail the INSERT with an `IntegrityError`. It is now a `duplicate_id` issue naming the owning pack (`test_element_id_taken_by_another_pack_is_an_issue_not_a_crash`).
- `failure-mode-visibility` — **CLI database errors.** `load` / `project --pack` against an unreachable or unmigrated DB printed a traceback. Now a one-line database error with the likely cause (verified on an unmigrated scratch DB).
- `pack_file.py` `_prune` — **zero cardinality.** `v not in (None, {}, [], False)` dropped a cardinality of `0`, because `0 == False` in Python. Identity checks are used now (`test_pack_file_round_trip_keeps_content_including_zero_cardinality`).
- `one-verdict` — **duplicate delete check.** `delete_component` first had its own reference check, duplicating `validate_pack`. It now trims the pack and goes through the same save verdict; the issues name the referencing edges and axioms (`test_delete_refuses_a_referenced_component_and_allows_a_free_one`).
- `early-exit-keeps-the-record` — **delete audit.** `delete_component` committed the delete and its audit event in two transactions, so a failure between them lost the record. Both now commit together, and every store failure rolls back.
- `ambiguous-signals` — **content hash scope.** The hash included the derived axiom `plainLanguage`, so re-saving a loaded pack read as a change. `content_json` now excludes it.
- `out-of-order-and-repeated` — **concurrent saves.** Two concurrent saves of one pack could both pass the version check (lost update). The pack row is now read `FOR UPDATE`.
- `test-that-cannot-fail` — **lock test.** The first lock test used `lock_timeout` and passed even with the lock removed, because the contender blocked later on the holder's UPDATE. It was rewritten as a threaded lost-update test that fails without the lock (mutation above).
- `docs-match-behaviour` — **stale docs.** The S1 design doc named `patterns.py` (renamed `catalog.py`, since it sat beside a `patterns/` data dir) and a `patterns` table (not built — the catalog file is the single definition). It also called the golden file "hand-written" (it was generated, then reviewed triple by triple; its header now says so). The approach note used a `{{component:<id>}}` placeholder and `component_*` table names. SPECS had neither the tables nor the CLI. All corrected.

Also recorded, not fixed in S1:

- `minimal-host-dependency` — **maplib extras.** maplib depends on `fastapi[standard]` (pulling in `fastapi-cloud-cli`, `sentry-sdk`, `uvicorn[standard]`). Nothing in OTS imports or starts them. Raised to the PO and tracked as PB-097.
- `environment-parity` — **pre-existing drift.**
  - `alembic check` reports model/migration drift on `agent_schedules` and on JSONB nullability.
  - The API `Dockerfile` lacks `rdflib`, `pyshacl` and `maplib`, and copies only `services/api`.

  Both pre-date S1 (PB-098). S1 does not import the new library from the running API.
- `backlog-discipline` — **S2 import source.** The S2 source (`services/ingest/cache/*.jsonl`) is git-ignored (PB-099), so it must be decided before S2 starts.

## Pass 2 — findings: 2

Sibling search (`grep-for-siblings`) on the Pass 1 fixes, following the data:

- `grep-for-siblings` — **whitespace-only text.** The empty-string fix covered pattern args only. Component key/label, attribute key/label, relationship label and pack id/name still accepted whitespace-only text (`not value` vs `not value.strip()`). All now go through `_text()`; tests `missing_label:role-ap` (blank label), `missing_label:attr-supplier-name` (blank key) and `missing_arg:rel-invoice-po` (blank label).
- `validate-on-the-receiving-side` — **wrong JSON types.** Pack files with the wrong JSON shapes crashed with `AttributeError` / `ValueError` before validation: a component given as a string, `args` as a string, `dependencies` as a string, a non-object attribute. `_check_shapes` now raises `PackFileError` first (`test_pack_file_rejects_wrong_json_types`, 4 cases).

## Pass 3 — findings: 0

Re-read the full S1 diff against the levers after Pass 2:

- `validate.py`, `template_store.py` (save, foreign ids, dependents, row replacement, delete), `projector.py`, `pack_file.py`, `cli.py`, `catalog.py`, `axioms.py`, the migration and the tests.
- **Rules:** every rule in `validate_pack` has a broken-fixture test that asserts the code *and* the element id, and also asserts that projection refuses.
- **SHACL:** both the custom-shape path and the default-shape path are forced to fail.
- **Replay and locking:** identical replay, stale versions, the row lock and cross-pack dependents are exercised against Postgres.
- **Scope:** `.claude/launch.json` (dev preview config, not gated, not product code) is the only other working-tree change this session and is outside this design's scope.

Gates re-run after the last fix: API **115 passed**; ruff check + format clean on the new files.

## Pass 4 — findings: 0

S2 changed files inside S1's scope: `ots.stottr` (additive ValueStream/Includes/`code`), `catalog.py` (`PartOf` may target Activity), `validate.py` (function-unit catalog check), `template_store.py` (`SaveResult`, `stored_version`), the CLI, and the tests, now using shared `template_fixtures.py`.

These were re-reviewed with three full passes over every lever, recorded in `.agent-rfc/reviews/template-component-model-s2.md` (Pass 1: 11 findings, Pass 2: 5, Pass 3: 0). All S1 findings stay fixed:

- the mini P2P golden projection is unchanged (asserted);
- the S1 broken-fixture, SHACL, replay, stale-version, dependency, id-collision and row-lock tests all pass (164 passed overall).

## Pass 5 — findings: 0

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
                                      docs/superpowers/plans/2026-09-15-template-component-model-s1.md
Group 5 · Intuitive UI                [x] n/a — no screen or control
Group 6 · Signal integrity            [x] checked
Group 7 · Auth & session integrity    [x] n/a — no cookie, bearer or session

Tests added/updated:      see passes above
Mutation-checked:          yes — see Built evidence
Fixtures re-pinned:        golden mini-p2p.expected.ttl pinned once (generated, reviewed triple by triple)
Gates run locally:         API+ingest pytest, web npm test, ruff (template files),
                          KG regenerated 2026-09-15. Not run at build time and
                          now run: security harness --strict (fails on PB-101
                          placeholders, pre-existing), IDE drift (skipped: no
                          templates/agent-rules.yaml).
Declared gaps:             OTel and Pydantic were missing at build time — fixed by
                          the conformance slice; PB-050, PB-101, PB-103 remain.
```

## Pass 6 — findings: 0

- `single-source-of-truth` — OK. Overlap only: `services/templates/tracing.py` tenant id is the yaml declaration. See `.agent-rfc/reviews/tenant-id-declaration.md`. No template-model finding.

## Pass 7 — findings: 0

- `single-source-of-truth` — OK. Overlap only: template `project.name` and `agent.owner_id` follow `tenant.yaml`. See `.agent-rfc/reviews/tenant-name-owner.md`. No template-model finding.

## Pass 8 — findings: 0

- `ambiguous-signals` — OK. Overlap only: a missing name or owner raises. No template-model finding.

## Pass 9 — findings: 0

- `grep-for-siblings` — OK. `services/api/db_models.py` also carries wizard columns (`enterprise_functions`, `value_streams_config`). Those columns are asserted by `test_step1_scope_directory.py`, which passed in the step suite (30 pass). This pass did not change the template tables.

## Pass 10 — findings: 0

- `gate-integrity` — OK. Three `except` handlers in `services/templates/tracing.py` now carry `# fail-open:`. Attribute writes, `record_exception`, and flush still do not replace the step's error. The guardrail can see the reason. Behavior is unchanged.
