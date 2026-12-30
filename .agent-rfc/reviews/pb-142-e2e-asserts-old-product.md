# Review — pb-142-e2e-asserts-old-product

Design: `.agent-rfc/designs/pb-142-e2e-asserts-old-product.md`

**Files:** `apps/web/e2e/lib/api.ts`, `apps/web/e2e/lib/demo-recording-flow.ts`,
`apps/web/e2e/p0-scope-gates.spec.ts`, `apps/web/e2e/reality-scoped-edit.spec.ts`,
seven docs (`handoff.md` among them) and the knowledge-graph fixture. **No
product file.**

Every path was checked with `pg._any(path, pg.design_scope(text))`. The scope was
widened once, before the edit, by `docs/UserManual.md`. Next guide read, as
`apps/web/AGENTS.md` asks:
`node_modules/next/dist/docs/01-app/02-guides/testing/playwright.md` (next@16.2.9).

## Measurements

**Before**, on `146cc00` (PB-129's run 4): 4 passed, 4 failed in 5.5 min.

| Run | Result |
|-----|--------|
| 1 · the four failing specs, first version of the fix | **4 passed** in 2.6 min. The PDF and audit steps ran for the first time and passed |
| 2 · `demo-script`, with those two assertions made to read what the step produced | 1 passed, 52.4s |
| 3 · the whole `chromium` project, final files, API on `36dc57e` | **8 passed, 2 skipped, 0 failed** in 3.9 min. The skips are the two `sso-login` tests, which skip themselves without Keycloak |

## Pass 1 — findings: 5

1. **`test-that-cannot-fail`: the audit step accepted any row.** Creating an
   engagement writes one, so it could never be empty. It now wants the row
   `teleology · status changed`, `to: approved`, by the stakeholder.
2. **`test-the-contract`: the PDF step read a banner.** It now reads the
   downloaded file and wants `%PDF-`.
3. **`untrusted-headers-are-not-a-session`.** Two specs sent
   `X-OTS-Function-Units`, ignored since PB-048. With the header still there,
   `reality-scoped-edit`'s "without sales" case would have run with sales. It now
   changes the participant record and sees the same edit go from 200 to 403.
4. **`failure-mode-visibility`: a cleanup nobody read.** `reality-scoped-edit`
   deleted as `user-consultant-1`, who is not on an engagement the UI created as
   `user-consultant`. `deleteEngagement` asserts 204.
5. **`docs-match-behaviour`: people hit the same 404.** `manual-test-script.md`
   § 4.7 and `UserManual.md` corrected. `docs/DemoScript.md` Scene 6 step 3 has it
   too; that file is gitignored, so it goes to the owner in the report and on
   PB-139's row. The rest of the manual script's § 4 names screens that are gone:
   filed as **PB-145**.

## Pass 2 — findings: 2

Scope: every new or changed assertion, by mutation. Product-side mutations ran in
a scratch copy of `146cc00`, served on the e2e API port that Playwright reuses, so
no product file in the repo was touched. Test-side ones were restored by sha256.

| Mutation | Fails on |
|----------|----------|
| S1 · one covered stream is enough to tick Current Flow | ticks: one extra |
| S7 · Initiatives never completes | ticks: one missing |
| S2 · the approval is audited under another action | no such row in the audit trail |
| S3 · the export returns text, not a PDF | `not a` for `%PDF-` |
| S4 · every participant gets every unit | `p0` status 200 for 403; `reality` retarget 200 for 403 |
| S5 · the retarget check removed | `reality` retarget: 200 for 403 |
| S8 · the current-unit check removed | `reality` out of scope: 200 for 403 |
| S6 · the participants route drops `functionUnits` | `addParticipant`: the record differs |
| T1 · the journey does not add the stakeholder | "O2C stream teleology approved." never shows |
| T2 · someone not on the engagement adds the participant | `addParticipant`: 404, with the API's text |
| T3 · delete as someone not on the engagement | `deleteEngagement`: 404 for 204 |
| T4 · `p0` does not add the stakeholder | 404 for 403, the original failure |

1. **`gate-integrity`: two reds that proved nothing.** The first S1 stopped at
   the workshop page and the first S7 at the ontology page, before the assertion
   they were for. The Fuseki container had been OOM-killed at 05:34:34 UTC
   (`OOMKilled: true`). Both were thrown away. The harness then demanded the
   intended assertion in the output and a live Fuseki, and all of S1, S7, S2, S3
   and S8 were run under it.
2. **`check-that-fires-on-everything`: S4 hides the out-of-scope case.** It stops
   at the retarget line, so nothing showed the last assertion could fail. S8 was
   added for it.

The kill itself is evidence for **PB-130**, recorded on its row: 1 GB heap in
force, no local model loaded when checked a few minutes later.

## Pass 3 — findings: 2

1. **`docs-match-behaviour`: the skips were missing from the first draft of the
   E2E row**, and the manual script said `sso-login` needs
   `--project=sso-required`. It is in `chromium` and skips itself without
   Keycloak. Every place that quotes the run now says 8 passed, 2 skipped.
2. **`aggregates-name-their-scope`: "no model running" at the kill** was not
   observed at that moment. Reworded on PB-130's row and above.

## Pass 4 — findings: 0

Scope: the whole diff again. No product file; no literal endpoint in code; no
status expectation relaxed; no wait raised; the owner's three files unstaged. The
19 engagements these runs left were deleted through the API (19 × 204).

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — one helper each to add a participant and to delete; the stakeholder's id comes from `defaultIdentityForRole`. `authHeaders` was not usable: it returns {} outside a browser.
Group 2 · Quality / safety            [x] checked — 403 and 404 stay distinct; T4 reproduces the original 404 for 403.
Group 3 · Architecture / hygiene      [x] checked — test files only, no package. PB-142 archived, PB-145 opened, PB-130 and PB-139 annotated.
Group 4 · Process                     [x] checked — design first; the specs were red before; staged by explicit path; not pushed.
Group 5 · Intuitive UI                [x] checked — no screen changed. A stakeholder who is not on the engagement still sees Approve and gets "Engagement not found": noted on PB-139.
Group 6 · Signal integrity            [x] checked — ticks are named, not counted; the audit and PDF steps read what was produced; two reds caused by a dead Fuseki were discarded and rerun.
Group 7 · Auth & session integrity    [x] checked — function units come from the record; the ignored header is gone from both specs.

Tests added:           no new spec; four specs and two helper files changed
Mutation-checked:      yes — 12, each failing on its intended assertion.
Fixtures re-pinned:    KG fixture rebuilt.
Gates run:             2026-12-25 on 36dc57e + this change.
                         e2e chromium, serial, on the stub: 8 passed, 2 skipped (sso-login, no Keycloak), 0 failed in 3.9 min
                         web  npm test: 272 passed
                         tsc --noEmit: 37 (ratchet 37)   lint: 14 errors, 10 warnings (ratchet 14)
                         API  test_endpoints_config + test_credentials_from_env: 18 passed
                         kg check: 456 files, 217 guardrails, 1,324 edges
                         burndown: MATCH
                         Not run: the full API suite (no Python changed; 549 passed on 36dc57e under PB-141); e2e sso-required; CI (nothing was pushed).
```

## Pass 5 — findings: 0

Scope: PB-105 against this design, by reading the change in `demo-recording-flow.ts`. The sign-off above is for this design's own work and is not repeated.

The journey now asserts the product as it is: "Continue to Sign-Off" and `/handoff`. It still expects exactly Scope and Initiatives to be ticked, by name.

Run for this pass on 2026-12-30: `npm test` 304 passed, `tsc --noEmit` 0. The browser suite was not rerun for this pass; PB-105's own run was 66 passed. Not checked by CI.
