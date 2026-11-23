# Review — template model conformance (Pydantic V2 + OTel)

Design: `.agent-rfc/designs/template-conformance.md`. Plan: `docs/superpowers/plans/2026-09-15-template-conformance.md`, written **before** the build this time.

Reviewed against `docs/review-levers.md` (every lever, every pass) and AgentSmith's `validation-checklist.md`.

**Built evidence (2026-09-15, local stack):**

- **Failing tests first.**
  - `test_template_models.py` failed on 17 `dataclasses` uses.
  - `test_template_tracing.py` errored because `services.templates.tracing` did not exist.
  - After the build, both pass.
- **Test gates:**
  - API + ingest (`… pytest services/api/tests services/ingest/industry_agent/tests services/ingest/tests`): **175 passed**.
  - Web unit (`cd apps/web && npm test`): **98/98**.
  - The tracing tests also pass with `OTEL_EXPORTER_OTLP_ENDPOINT` set.
- **Lint:** `ruff==0.15.20 check` and `format --check` are clean on all 21 template files. There is no churn outside touched lines.
- **Behaviour pins unchanged:**
  - the mini P2P golden projection;
  - `verify-baselines --all` → `equal 60, diff 0, not_comparable 5, missing_baseline 0`, in 37 s (35 s before the Pydantic conversion).
- **Live export:** `OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:6006/v1/traces ots-templates validate …` printed "exporting spans to …". Phoenix `GET /v1/projects/default/spans` returned `agent.template.cli.validate` with `tenant.id=aqlaar-teleology-studio`, `agent.name=ots-templates`, `agent.role=template-cli`.
- **Mutation checks:**
  - binding `tenant_id=None` in `template_span` fails all 4 identity tests (restored, diff-verified);
  - the AST scanner's own failure is proven by `test_scanner_can_fail`.
- **Knowledge graph** regenerated (`scripts/map_codebase.py`): 679 nodes, including `services/templates/tracing.py`.

## Pass 1 — findings: 4

**Group 1**

- `one-catalog` — **finding:** the baseline-comparison status list was spelled out in the model comment, the new span counts and the CLI summary. Now `baseline_check.STATUSES`, read by both.
- `no-redundant-artifacts`, `no-copy-paste`, `search-before-writing`, `parameterize-dont-clone`, `one-verdict`, `pin-unremovable-duplicates` — OK. The runtime is reused. The local `_NoSpan` exists only for when `runtime` cannot be imported, so the runtime's `_NoopSpan` isn't reachable.
- `merge-the-right-copy` — N/A.

**Group 2**

- `when-the-fallback-fails` — **finding:** `template_span` imported `runtime` unguarded. Without the runtime, `project()` / `save_pack()` would raise `ImportError`, breaking the rule that tracing never breaks a step. It now falls back to a no-op span with a one-time warning (`test_steps_still_run_when_the_runtime_is_unavailable`).
- `environment-parity` — **finding:** the owner assertion hard-coded `tenant.yaml`'s value. The runtime lets `AGENT_OWNER_ID` win, so the test would fail on a shell that sets it. The assertion now follows the runtime's precedence.
- `use-existing-apis`, `no-fake-offline-fallback`, `guards-must-be-able-to-fail`, `out-of-order-and-repeated` (provider install is once per process), `validate-on-the-receiving-side` — OK.
- `consistent-auth-gates` — N/A.

**Group 3**

- All eight levers — OK:
  - `declared-vs-enforced`: `tenant.owner` is read by `resource_attributes` and asserted;
  - `implemented-not-invoked`: the CLI callback installs the provider; the API process does not yet (PB-103).

**Group 4**

- All six levers — OK:
  - `design-before-code`: plan + design came before code;
  - `grep-for-siblings`: non-template dataclasses (PB-102) and uninstrumented OTS paths (PB-103) are logged with triggers.

**Group 5** — N/A (no screen).

**Group 6**

- `ambiguous-signals` — **finding:** `configure_cli_tracing()` re-read the environment for its notice. A process that installed the provider without an exporter, then had the endpoint set, would print "exporting spans to …" while exporting nothing. The notice now reports the provider this module actually installed, or says one was installed by other code (`test_notice_describes_the_installed_provider_not_the_environment`).
- Others — OK. `test-the-contract`: spans are asserted from the exporter.

**Group 7** — N/A.

## Pass 2 — findings: 2

- `docs-match-behaviour` — **finding:** the design doc still said:
  - `agent_span(…, name="ots-templates")` — the runtime's own first parameter is `name`, so `agent.name` is set on the opened span;
  - the model test "inspects imported classes" — it scans source with the AST;
  - and it omitted the third notice state and the no-runtime fallback.

  All corrected.
- `environment-parity` — **finding:** `test_cli_wraps_the_command_and_says_whether_spans_are_exported` asserted the literal "NOT exported" notice, true only if no endpoint was set when this process first installed its provider. It now asserts the notice matches the installed provider, and passes with and without an endpoint in the shell.
- Every other lever — OK (Groups 5 and 7 N/A).

## Pass 3 — findings: 0

- Every lever again over the final tree.
- The design, plan, SPECS §3.4, OPERATIONS §3.3 and backlog (PB-097 transitive deps, PB-101–PB-104) match the build.
- Gated files are all in this design's scope, `.agenticframework/tenant.yaml` included.
- Gates re-run after the last fix: 175 passed, web 98/98, ruff clean, knowledge graph regenerated.

## Sign-off (validation-checklist Step 4)

```
Group 1 · DRY & shared code           [x] checked
Group 2 · Quality / safety            [x] checked
Group 3 · Architecture / hygiene      [x] checked
Group 4 · Process                     [x] checked
Group 5 · Intuitive UI                [x] n/a — no screen or control
Group 6 · Signal integrity            [x] checked
Group 7 · Auth & session integrity    [x] n/a — no cookie, bearer or session

Tests added/updated:      test_template_models.py (4), test_template_tracing.py (6),
                          test_template_store.py (+1 save_pack span); keyword-only
                          constructor edits in test_template_import_apqc.py
Mutation-checked:          yes — tenant binding removed → 4 identity tests fail;
                          scanner proven by test_scanner_can_fail
Fixtures re-pinned:        n/a — golden projection and baseline contract unchanged
Gates run locally:         API+ingest pytest (175), web npm test (98), ruff check +
                          format --check (template files), map_codebase.py (KG).
                          Tree = working tree CI would check out, apart from
                          uncommitted status.
Declared gaps:             (1) llm.model_name not stamped — no LLM on these paths;
                          (2) live Phoenix export verified manually, not in CI;
                          (3) CI Security harness --strict and repo-wide ruff stay
                          red for pre-existing reasons (PB-101, PB-050);
                          (4) the API process installs no provider yet (PB-103).
```

## Why rules were partly or not followed in S1/S2 (root causes)

| Rule | What happened | Root cause |
|------|---------------|------------|
| OTel spans (§3) | None added | **Not in any design-time prompt.** The design template (`## Problem / ## Approach / ## Levers`) and the process gate check only review levers, and no lever says "trace this". OTS product code had no OTel precedent for `search-before-writing` to find. The rule lives in `.cursorrules`, which nothing re-surfaced at design time. |
| Pydantic V2 (§7/§17) | Dataclasses used | **Local precedent beat the written rule.** `services/api/audit.py` and ingest used dataclasses, and `matches-the-existing-component-language` style reasoning copied them. No lint or test encodes the rule, so nothing failed. |
| Knowledge-graph query (session start) | Skipped | **Unenforced checklist step.** The SessionStart hook states the three process gates only; the knowledge-graph step exists only in CLAUDE.md prose. |
| CI gates (validation Step 3) | Ran API/web/ruff subset | **Documentation steered the subset.** `docs/review-levers.md` "Repo gates" lists Unit/API/E2E only; the knowledge graph, IDE drift and security harness steps are only in the workflow YAML. `run-the-gates-ci-lists` was applied to the table, not to the workflow. |
| Plans in `docs/superpowers/plans/` | Skipped for S1/S2 | **Two conventions, one enforced.** The process gate enforces `.agent-rfc/designs/`; CLAUDE.md says `docs/superpowers` is authoritative. The enforced convention was followed and the unenforced one dropped. |
| Validation sign-off block | Findings recorded without the block | **Format not machine-checked.** The gate parses `## Pass N — findings: K` only. |
| Transitive dependency approval | maplib extras not approved | **No dependency diff surfaced at design time.** Approval covered the top-level package; nothing listed what `uv lock` added. |
| Terse output (§6) | Long explanatory replies | **Conflicting pull.** Discussion requests and "explain" asks invited prose; no mechanism enforces it. This one is judgement, not tooling. |

The common thread: **what the gates check was followed, and what only the docs said was followed from memory.** Levers are enforced at design time (`## Levers` must cite them) and at review (passes). Pillars are not referenced by either, so they depend on recall.

## Enforcement proposal — from the time of design (PB-104)

1. **A required `## Pillars` section in every design**, checked by `process_gate.py check_design` the same way `## Levers` is.
   - One line per pillar that can apply: tracing, stack models, dependencies, tests, untrusted content, secrets, cost routing, knowledge graph, plan.
   - Each line states **applies → how**, **n/a → why**, or **declared gap → backlog id**.
   - The gate rejects a design missing a pillar line, so the question is asked before code exists.
2. **Machine checks for the pillars that can be checked**, run by the stop hook and CI:
   - **Pydantic:** the AST scan in `test_template_models.py`, generalised to `services/**` with an allowlist that burns down (PB-102).
   - **Tracing:** an AST check that every Typer command and every `save_*` / `delete_*` / `import_*` / `project` entrypoint runs inside a span helper, plus exporter-based contract tests like `test_template_tracing.py`.
   - **Dependencies:** a script diffs `uv.lock` package names against the design's `## Pillars → dependencies` list and fails on unlisted transitive additions.
   - **Knowledge graph:** the stop hook runs `scripts/verify_system.py --check-kg` when top-level symbols change.
3. **The stop hook runs the gates CI lists**, by reading `.github/workflows/*.yml` steps rather than a hand-kept table. The Repo gates table in `review-levers.md` gets a test that parses the workflow (`pin-unremovable-duplicates`).
4. **One spec/plan convention.**
   - Design frontmatter gains `plan:` and `spec:` paths, which the gate resolves.
   - CLAUDE.md, `AGENTS.md` and `.cursorrules` name `.agent-rfc/designs` and `docs/superpowers/{specs,plans}` as one chain, not alternatives.
5. **The review sign-off block is parsed.** The gate requires the seven group lines plus "Tests added / Mutation-checked / Fixtures re-pinned / Gates run" before a review counts as clean.
6. **The SessionStart hook injects the pillar list and runs the knowledge-graph build**, so the rules are in context at the moment design starts, not only in files that might be read.

Items 1, 3, 5 and 6 change AgentSmith's vendored `scripts/process_gate.py` and hooks, so they belong upstream, with this repo as the evidence (credited like `fixture-truth`). Item 2's tenant-side checks can land here first.

## Pass 4 — findings: 0

- `single-source-of-truth` — OK. `services/templates/tracing.py` `_tenant_id` now reads `.agenticframework/tenant.yaml` only. It still does not import `runtime`. Recorded in `.agent-rfc/designs/tenant-id-declaration.md`. Span tests set a conflicting `TENANT_ID` and still expect `aqlaar-teleology-studio`.

## Pass 5 — findings: 0

- `single-source-of-truth` — OK. Overlap: template `project.name` and `agent.owner_id` now read `tenant.name` and `tenant.owner`. The module still does not import `runtime`. See `.agent-rfc/reviews/tenant-name-owner.md`.

## Pass 6 — findings: 0

- `ambiguous-signals` — OK. Overlap: missing `tenant.name` or `tenant.owner` raises `TenantDeclarationError` before the fail-open tracing notice. No template-model finding.
