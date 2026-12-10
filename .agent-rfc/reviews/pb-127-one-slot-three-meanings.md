# Review — pb-127-one-slot-three-meanings

Design: `.agent-rfc/designs/pb-127-one-slot-three-meanings.md`

**Files:** `services/api/fuseki_client.py`, `services/api/models.py`,
`services/api/tests/test_seed_pairing.py` (new),
`apps/web/lib/types/index.ts`,
`apps/web/lib/ontology/seed-promotion.ts` (new),
`apps/web/lib/ontology/seed-promotion.test.ts` (new),
`apps/web/lib/ontology/action-outcome.ts`,
`apps/web/lib/ontology/action-outcome.test.ts`,
`apps/web/components/ontology/ontology-workspace.tsx`,
`apps/web/components/ontology/thesaurus-panel.tsx`,
`docs/PRODUCT_BACKLOG.md`, `docs/PRODUCT_ARCHIVE.md`,
`.agent-rfc/fixtures/knowledge_graph.json`.

`apps/web/AGENTS.md` sends any code change here to a guide in
`node_modules/next/dist/docs/` first. Read:
`01-app/01-getting-started/05-server-and-client-components.md`. Both components
are already `"use client"` and stay so; `seed-promotion.ts` is a plain function
module with no React import, no server-only API and no `next/*` import. No
boundary moves.

## Pass 1 — findings: 4

**Finding 1 — the slot the consultant is watching moved under them.** I
rendered the background banner first and the action banner second, so a
background failure arriving while an action result was on screen pushed that
result down the page. The action slot is the one a click makes the consultant
look at, so it goes first and keeps a stable position; the background slot
slides in below it. `works-at-real-viewport-sizes`, and plain courtesy.

**Finding 2 — I glued the author onto the message when the component already
had a field for it.** `StatusBanner` takes a `title` (`:18`, rendered at
`:92-94`), which is exactly "who is speaking". I had written
`` `Automatic link draft failed: ${message}` `` into the message instead.
Fixed to use `title`, and then — Pass 2's finding — to carry the author on the
message rather than fix it to the slot. `matches-the-existing-component-language`.

**Finding 3 — the unknown-seed explanation was rendered once per concept
row.** A class with three promotable concepts and no pairing said the whole
sentence three times. The design said "a labelled badge", and a badge is what
the row needs: `describeUnknownSeedBadge()` → `Seed state unknown` on the row,
and `describeUnknownSeedState()` once below the list when any row is unknown.
Three assertions pin the split, including that the explanation is longer than
the label, so the two cannot be swapped back.

**Finding 4 — `handleLink` inlined a copy of `applyClassUpdate`.** The same
`setGraph`/`setSelectedClass` pair, 200 lines below the helper that does
exactly that. Replaced with the call. `no-copy-paste`.

**And a sibling that is NOT a copy, checked rather than assumed.**
`handleUnlink` looks like the same duplication and is not: it sets
`selectedClass` only when `selectedClass?.uri === classUri`, because it can
unlink a class that is not the selected one. `applyClassUpdate` sets it
unconditionally. Left alone — replacing it would have been a behaviour change
dressed as a cleanup.

## Pass 2 — findings: 2

**Finding 5 — a module constant named one background writer for all of
them.** After Finding 2 the author was `BACKGROUND_BANNER_TITLE =
"Automatic link draft"`, fixed to the slot. There is one background writer
today, so it was true today — and it is the kind of true that stops being true
without anyone noticing: the second writer inherits the first one's name and
the banner says a job wrote something it did not. `provenance-and-precedence`.
The author now travels on the message (`BannerState.title`), and
`showBackgroundWarning(author, message)` takes it.

**Finding 6 — `setdefault` would let a value that arrived with the dict
survive.** `enrich_equivalent_seeds` initialised `promotedConcepts` with
`item.setdefault("promotedConcepts", [])` before its two early returns. The
field is **derived** there on every path, so a value that came in with the
dict must be replaced, not kept. Nothing builds one today, which is precisely
why a comment would not have been enough: it is now an assignment, and a test
passes in a class dict carrying a stale pairing and asserts it is gone. The
source mutation back to `setdefault` fires.

Also checked and not findings:
- `conceptSeedState` takes only the two fields it needs, so `OwlClass` and the
  test's literals both satisfy it without a cast.
- `anyUnknownSeed` is `false` whenever the mapped-concept list is empty, so the
  explanation cannot appear above an empty list.
- The promote and demote responses go through `_class_or_404` →
  `enrich_equivalent_seeds`, so the pairing is on the response that
  `applyClassUpdate` stores. Proved end to end: `seed-promote` passes, and it
  asserts `Demote` appears after one promote.
- The `showDemote && !canPromote` → `Engagement seed` badge is unchanged, and
  so is the `/^Demote$/i` accessible name the spec matches.
- `promotedConcepts` is compared by equality only and never reaches a SPARQL
  string; on the web side it is rendered as text.

## Pass 3 — findings: 0

Re-read both diffs against the levers doc after Pass 1 and Pass 2 landed, and
re-measured every gate after the last edit rather than before it. Nothing new.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — the slow-notice sentence is written once (`describeSlowWork`) and `describeSlowAction` became a wrapper over it rather than a second copy for the seven non-concept actions; `handleLink`'s inlined `applyClassUpdate` is gone (Pass 1 Finding 4) and `handleUnlink`'s near-twin was checked and correctly left alone. The pairing is computed in the one place that already resolved every concept, instead of being inferred in the client.
Group 2 · Quality / safety            [x] checked — no credential, header, session or permission path is touched; `canEditAll` / `selectedClassEditable` still decide. `promotedConcepts` is built from URIs already in the graph, compared by equality, and rendered as text. The API change is additive: one field with a `default_factory`, and no route, query or response shape removed.
Group 3 · Architecture / hygiene      [x] checked — one thing declared rather than folded in: `handleDraftLinksWithAi` gets no deadline notice, with the 195.3s measurement that decides it and the reason a number cannot be picked yet. P3 and P10 are gaps against PB-103, not answers. Nothing else was found in scope that this record leaves open.
Group 4 · Process                     [x] checked — design before code, all 14 pillars answered, both records in this commit, every path checked with `pg._any(path, pg.design_scope(text))` and staged by explicit path. The design said "prefix the background message"; `StatusBanner` had a `title` field and the review says why the design's wording was not followed.
Group 5 · Intuitive UI                [x] checked — the action slot keeps a stable position and the background slot names its author in a heading; `Demote` appears only for a concept the server said is promoted, and where it cannot say, the row carries `Seed state unknown` with one explanation for the list rather than a control that might act on the wrong concept. Existing `StatusBanner`, `Badge` and `Button` idioms, semantic tokens only, no hex or oklch literal — `lib/nested-honesty.test.ts:44-52` and `lib/shell-type.test.ts:61-66` pin both files.
Group 6 · Signal integrity            [x] checked — 49 mutations, all fired, none survived: 41 assertion-side, each written to demand something FALSE, and 8 source-side, each a regression the tests must catch (the pairing field never initialised, `setdefault` restored, append-order instead of membership, every mapped concept called promoted, the model field made nullable, the class-level guess brought back, a missing pairing read as "no", and `describeSlowAction` no longer delegating). Each mutation was confirmed to have changed the file by hash before the run, and each file restored and re-hashed after.
Group 7 · Auth & session integrity    [x] n/a — no cookie, header, token or scope is read or written.

Tests added:           services/api/tests/test_seed_pairing.py — ten: only the promoted concept named (the two-concept case the `length > 0` expression got wrong), a class with nothing promoted, two concepts resolving to one seed both promoted while the seed list de-duplicates, a seed already on the class counting as promoted, an unresolvable concept excluded without raising, the field set on both early-return paths with no resolve attempted, an empty mapped list, the model's wire alias and its always-present default, and the field being derived rather than passed through.
                       apps/web/lib/ontology/seed-promotion.test.ts — nine: the promoted concept and its sibling, an empty list meaning nothing promoted, seeds-without-pairing being `unknown` for every concept, no-pairing-and-no-seeds being knowable, a null class, the pairing winning over a stale class-level seed, the unknown wording saying what is unknown and what to do without claiming a state, the three states being distinct, and the row label being short while the explanation is not.
                       apps/web/lib/ontology/action-outcome.test.ts — one added: non-concept work gets the same sentence, and the four concept actions ARE that sentence rather than a second copy.
Mutation-checked:      yes — 49, all fired. See Group 6.
Gates run:             2026-12-10 on 31592ab + this change.
                       API suite (Postgres 5434 + Fuseki 3030)            468 passed (458 before)
                       ci-web.yml's three steps, with BOTH .next/dev/types and
                       .next-sso-required cleared first (PB-120):
                         Unit (npm test)                 243 pass, 0 fail   exit 0  (233 before)
                         Type errors do not increase     38  / baseline 38  exit 0
                         Lint errors do not increase     14  / baseline 543 exit 0
                       ruff==0.15.20, as CI pins it:  ruff check . → All checks passed!
                                                      ruff format --check . → 174 files already formatted
                       bash .githooks/process-gate kg check                 ✅ 439 files, 183 guardrails, 116 edges
                       npx playwright test e2e/seed-promote.spec.ts e2e/reality-scoped-edit.spec.ts
                         --project=chromium --workers=1
                         seed-promote          ✓ passed (1.9m) — UNCHANGED spec, and the one
                           assertion that would catch the pairing being wrong
                         reality-scoped-edit   ✘ failed (5.6m) at :84, waiting for the link
                           "Compare against the loaded baseline"
                       reality-scoped-edit, MEASURED WITHOUT THIS CHANGE rather than assumed:
                         the ten changed files were stashed (`git stash push -u`), the spec re-run
                         on the same machine, and every file restored and verified byte-identical
                         by sha256. It FAILS THERE TOO, and earlier — at :63, stuck on
                         .../streams/o2c/ontology where it expected /teleology, 1.2m. So the
                         failure is not this change's; and because the two runs differ 4.7x in
                         duration, which of the two walls a given run hits cannot be attributed
                         here either way. Both are before the membership gate that S15's review
                         declares for this spec, so its failure point has moved since S15 and
                         PB-047 / PB-048 still own it.
                       lint findings in the ten changed/new files: zero. The 10 warnings and 14
                         errors are all in files this change does not touch; the errors are PB-113's.
Fixtures re-pinned:    .agent-rfc/fixtures/knowledge_graph.json — rebuilt with `agentsmith gate kg build` for the three new files (436 → 439 tracked, 181 → 183 guardrails). apps/web/ci-baseline.json unchanged: tsc 38, eslint 14 against a committed 543 that PB-120 owns.
Not done, declared:    handleDraftLinksWithAi has no deadline notice. Measured 195.3s for one engagement under PB-124's local model, so eight seconds would fire on every use and two hundred would be a number from one run on one machine. It has its own in-flight state. Naming a deadline for model-backed work needs PB-103's latency data.
                       PB-103 — none of these paths emits a span, which is the same reason as above seen from the other side.
                       PB-126 — alignments.ttl's 30 curated exactMatch triples are still unreachable; that is a product decision about which seed an APQC concept should get.
                       The e2e waits in apps/web/e2e/** are still written against a model that failed instantly; outside these globs, PB-124's record owns that residue.
Known red, declared:   reality-scoped-edit, failing before and after, measured both ways above; PB-047 / PB-048 own the gate it was declared against, and its failure point has moved since S15.
                       The full serial chromium suite was not re-run: this change touches the ontology screen, the thesaurus resolve and one API field, and the other specs' residue belongs to PB-124's record, which measured it.
GitHub Actions:        has still executed nothing on this main; unpushed, and nothing was pushed.
```
