# Review — pb-125-silent-promote

Design: `.agent-rfc/designs/pb-125-silent-promote.md`

**Files:** `services/api/fuseki_client.py`,
`services/api/tests/test_thesaurus_resolve.py` (new),
`apps/web/lib/ontology/action-outcome.ts` (new),
`apps/web/lib/ontology/action-outcome.test.ts` (new),
`apps/web/components/ontology/ontology-workspace.tsx`,
`apps/web/components/ontology/thesaurus-panel.tsx`,
`docs/PRODUCT_BACKLOG.md`, `docs/PRODUCT_ARCHIVE.md`,
`.agent-rfc/fixtures/knowledge_graph.json`.

`apps/web/AGENTS.md` sends any code change here to a guide in
`node_modules/next/dist/docs/` first. Read:
`01-app/01-getting-started/05-server-and-client-components.md`. Both components
are already `"use client"` and stay so; the new module is a plain function
module with no React import, no server-only API and no `next/*` import, so it
is importable from either side. Nothing here adds a boundary.

## Pass 1 — findings: 3

**The backlog row's diagnosis was wrong, and that is the first thing this pass
checked.** PB-125 was filed against the silent early return at
`ontology-workspace.tsx:377-379`. The reproduced run's Playwright trace shows
`POST .../o2c/seeds/promote` **sent** at 13:43:27.430 with status **-1** — never
completed. A request that was sent is a request whose handler ran past that
guard. Direct `curl` against the same stack with no browser: `000` after
**120.1s**, then `000` after **100.0s**; idle and warm the same call answers
**200 in 3.0s**. Every step of the path, run out-of-process, is fast and
correct (`_class_has_concept_mapping` 0.20s, `resolve_concept_exact_match` 1.03s
→ `('https://schema.org/Order', 'Order')`, `promote_seed` 0.87s, `fetch_class`
0.13s, `enrich_equivalent_seeds` 1.07s), and the hung runs' writes **did land**.
So nothing was broken; the request was slow, and the screen had no way to say
so. The record carries the correction rather than the original wording.

**Finding 1 — the notice's wording could drift from the timer that armed it.**
`runWithSlowNotice` defaulted `delayMs` to `ONTOLOGY_SLOW_ACTION_MS` and
`describeSlowAction` defaulted its `delayMs` to the same constant,
independently. Two defaults for one number: raise the deadline at the call site
and the message keeps saying "8 seconds". Fixed by having `runWithSlowNotice`
hand the elapsed deadline to `onSlow`, so the sentence quotes the timer that
actually fired. Two assertions pin it: `told` is `[1_500]` for a 1,500 ms
deadline, and `told[0] === timers.armed[0].ms`. `failure-is-not-a-result`: a
report that states a number it did not measure is not a report.

**Finding 2 — `describePendingAction` was implemented and tested for all four
actions and invoked for two.** The Promote and Demote controls got the in-flight
label; the Map button in the search results and the unmap `X` did not, so a
slow map still looked like a dead button — the same defect this record is about,
left in two of the four places it occurs. `implemented-not-invoked`. Fixed: Map
shows `Mapping…` with the spinner, and the `X` swaps to the spinner with
`aria-label="Removing…"` so the state is announced and not only drawn.

**Finding 3 — I fixed four of nine silent guard exits in the same file.**
`grep-for-siblings`. After the four thesaurus handlers went through
`runConceptAction`, `ontology-workspace.tsx` still had five handlers whose
guards returned without a word: `handleDraftLinksWithAi` (`!canEditAll`),
`handleApplyBpmnLink` and `handleApplyConceptMapping` (`!canEditElement(unit)`),
`handleSaveClass`, `handleGoalLink`, `handleLink` and `handleUnlink`
(`!selectedClass || !selectedClassEditable`). Fixing the measured four and
leaving the rest would have left the file half-honest. Each now says what is
missing. Deliberately **not** abstracted into `describeActionRefused`: those
actions are not concept actions, and widening `OntologyActionKind` to carry
"save" and "link" would make the module about something larger than it is.
The remaining `return`s in the file are the load path's generation guards
(`loadData`, `:166/:175/:200`), where returning silently is the correct
behaviour — a newer load won, and saying so would be noise.

## Pass 2 — findings: 1

**Finding 4 — the slow notice lands in the single banner slot that already
holds two meanings.** `ontology-workspace.tsx` keeps one `banner`
(`:102`, `:109-119`), and the drafting agent writes
`Link draft failed: …` into it from `draftSettled` (`:180`) up to ~25 seconds
after the page settles. The 8-second notice can therefore be overwritten by a
background job's failure, or overwrite it. This is the collision the
2026-12-10 handoff § 5.4 already declares unowned, and it is **not** fixed
here: separating the slots means a second region and a decision about
precedence across every workspace that copies this pattern.

What this change does do is stop adding a *third* meaning — silence — to that
slot, which is strictly better than before and is the whole of PB-125.
Declared as a residue with a backlog row rather than half-separated.
`ambiguous-signals`.

Also checked and not findings:
- `isWorking` compares both kind and concept URI, so the label never appears on
  a row that is not the one acting. `linking` still disables all of them, which
  is the existing `no-double-submit` behaviour and is not loosened.
- `framework_from_concept_uri` returns a framework only if it is already a
  member of `list_thesauri()`, so a hostile `…/thesaurus/<anything>/x` cannot
  put its own text in a graph name; it falls through to the scan and 404s.
- The shortcut keeps the full scan as a fallback, so a concept that resolves
  today cannot stop resolving. Pinned by
  `test_resolve_falls_back_to_the_scan_when_the_named_graph_is_silent`.
- `_concept_exact_match_in` returns `(concept_uri, label)` when a concept is
  declared with no `skos:exactMatch`, exactly as the old loop's first match
  did. Behaviour preserved, not narrowed.
- `runWithSlowNotice` with a `delayMs` of 0 or less would fire the notice
  before the work. Not reachable from this code — the only caller passes the
  constant — and guarding it would be a check that cannot fail here.

## Pass 3 — findings: 0

Re-read both diffs against the levers doc end to end after Pass 1 and Pass 2
landed. The Playwright spec was re-run unchanged and passes. The web gates were
re-measured after the last edit, not before it. Nothing new.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — four copies of the same handler shape became one `runConceptAction`; the wording for all four actions lives in one module instead of eight inline string literals. On the API side the query moved into `_concept_exact_match_in` and is written once, called from the shortcut and the fallback. `handleApplyConceptMapping` is left as a second `mapConcept` call site on purpose: it acts on a proposal's class, not on `selectedClass`, so it cannot go through the runner — declared in Pass 2.
Group 2 · Quality / safety            [x] checked — no credential, header, or permission path is touched; `canEditAll` / `selectedClassEditable` still decide, they just say so now. The URI segment is validated against the TTLs on disk before it can reach a graph name. No check got weaker: the full scan is kept as the fallback and the one data property the shortcut rests on is proven by a test over all 17 TTLs rather than asserted.
Group 3 · Architecture / hygiene      [x] checked — three things surfaced and declared instead of folded in: the single-banner collision (Pass 2, handoff § 5.4, now PB-127), `alignments.ttl`'s 30 unreachable exactMatch triples (PB-126), and `thesaurus-panel.tsx:117`'s per-class `showDemote`, which the panel cannot fix because only the server knows which seed pairs with which concept (PB-127's sibling, filed with it). P3 and P10 are gaps against PB-103, not answers.
Group 4 · Process                     [x] checked — design before code, all 14 pillars answered, both records in this commit, scope checked with `pg._any(path, pg.design_scope(text))` for every path and staged by explicit path. The backlog row's stated mechanism was disproved by the trace and the record says so rather than quietly fixing something else.
Group 5 · Intuitive UI                [x] checked — the acting control now says which action is running (`Promoting…`, `Demoting…`, `Mapping…`, and `Removing…` as the `X`'s aria-label, so it is announced and not only drawn), and an unanswered request says so at 8 seconds without claiming failure. Button variant, size, spinner and semantic tokens are the panel's existing idiom; no hex or oklch literal, which `lib/nested-honesty.test.ts:44-52` pins for this file.
Group 6 · Signal integrity            [x] checked — 64 mutations, all fired, none survived, each confirmed to have changed the file first and each file restored by hash afterwards. Both suites were read red first: the API tests 5 failed / 3 passed (the 3 are the data invariants, which hold before and after, and the scan-everything test, which the old code satisfied) → 8 passed; the web test `Cannot find module '@/lib/ontology/action-outcome'` → 11 passed.
Group 7 · Auth & session integrity    [x] n/a — no cookie, header, session, token or scope is read or written. The authorization decisions are the same booleans as before; only their silence changed.

Tests added:           services/api/tests/test_thesaurus_resolve.py — eight: the framework read off the URI (three shapes), the three URIs that must yield None, one graph loaded and one queried for a Schema.org concept, one graph for the last-sorting framework, the fallback still reaching a graph the URI did not name, the named graph not paid for twice, the 404 and its message when the URI names nothing, all 17 scanned in that case, zero cross-framework concept declarations over 29,480, and alignments' 30 unreachable exactMatches.
                       apps/web/lib/ontology/action-outcome.test.ts — eleven: the four pending labels, the slow notice naming the action and never saying "failed" or "succeeded", the deadline it quotes being the one armed, the server's own words kept and the four named fallbacks, a blank detail falling back, the two refusal wordings and neither ever empty, the fast path arming and disarming one timer with no notice, the failure path rethrowing and still disarming, the slow path notifying exactly once and still returning its value, a custom deadline, `run` called once, and a notice that throws not taking the action down.
Mutation-checked:      yes — 64, all fired. 24 on the API assertions and 40 on the web assertions, every one written to demand something FALSE rather than something weaker (the mistake plan PB-124's Pass 1 recorded). Each mutation's effect on the file was verified by hash before the run, and the file restored and re-hashed after.
Gates run:             2026-12-10 on 917d945 + this change.
                       API suite (Postgres 5434 + Fuseki 3030)            458 passed (450 before)
                       ci-web.yml's three steps, with BOTH .next/dev/types and
                       .next-sso-required cleared first (PB-120):
                         Unit (npm test)                 233 pass, 0 fail   exit 0  (222 before)
                         Type errors do not increase     38  / baseline 38  exit 0
                         Lint errors do not increase     14  / baseline 543 exit 0
                       ruff==0.15.20, as CI pins it:  ruff check . → All checks passed!
                                                      ruff format --check . → 173 files already formatted
                       bash .githooks/process-gate kg check                 ✅ 436 files, 181 guardrails, 116 edges
                       npx playwright test e2e/seed-promote.spec.ts --project=chromium
                         BEFORE: 1 failed (45.9s) — `getByRole("button", {name: /^Demote$/i})`
                                 not found after 30s; trace shows the promote POST at status -1
                         AFTER:  1 passed (17.6s) — spec UNCHANGED, not one assertion weakened
                       resolve_concept_exact_match against a Fuseki with all 17 thesaurus graphs
                         dropped and verified at 0 triples:
                         BEFORE: cold 7.4s, warm 2.1s      AFTER: cold 0.2s, warm 0.0s
                       lint findings in the four changed/new files: zero. The 10 warnings
                         (8 at the 2026-12-09 reading) are in files this change does not touch;
                         the 14 errors are unchanged and are PB-113's.
Fixtures re-pinned:    .agent-rfc/fixtures/knowledge_graph.json — rebuilt with `agentsmith gate kg build` for the new module and test. apps/web/ci-baseline.json unchanged: tsc 38, eslint 14 against a committed 543 that PB-120 owns.
Not done, declared:    PB-126 — alignments.ttl's 30 skos:exactMatch triples are unreachable: that graph declares no skos:Concept and the resolve query requires one in the same graph. Which seed an APQC concept should promote to is a product decision.
                       PB-127 — one banner slot for two meanings (Pass 2), and `thesaurus-panel.tsx:117`'s `showDemote = equivalentSeeds.length > 0`, which shows Demote on every promotable row of a class once any one of them is seeded. The panel cannot pair concept URIs with seed IRIs; only the API can.
                       The other five handlers in this file get a word from their guards but no deadline notice — the measured latency defect was promote, and `handleSaveClass`/`handleGoalLink`/`handleLink` have not been measured. Named in PB-127.
                       PB-103 — neither `seeds/promote` nor the resolve emits a span, so "this took 120 seconds" is still invisible to operators. P3 and P10 are gaps.
                       The e2e waits in `apps/web/e2e/**` are still written against a model that failed instantly; outside these globs, and PB-124's record owns that residue.
Known red, declared:   none introduced. `seed-promote` was the one spec this record owns and it now passes unweakened. The full serial chromium suite has not been re-run here: this change touches the ontology screen and the thesaurus resolve, and the other specs' residue belongs to PB-124's record, which measured it.
GitHub Actions:        has still executed nothing on this main; unpushed, and nothing was pushed.
```
