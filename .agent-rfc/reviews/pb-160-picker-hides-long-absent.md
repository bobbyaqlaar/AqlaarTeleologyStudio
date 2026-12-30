# Review — PB-160, the picker hides people who have not signed in for 12 months

Design: `.agent-rfc/designs/pb-160-picker-hides-long-absent.md`. Levers: `docs/review-levers.md`.

## Pass 1 — findings: 1

Scope: the code and test diff, every reader and writer of `people`, and the mutation runs.

1. **`docs-match-behaviour`: the web service's comment still said the search returns everyone who has
   signed in.** It names the 12 months.

## Pass 2 — findings: 0

Scope: the whole final diff, code, tests and docs, all seven groups, after the full runs.

Declared, not fixed:

- Someone who signs in from a link to an engagement they are not on gets 404 and is recorded when they
  next open the engagement list. The picker and the manual say to open the list once.
- People known only from demo headers stay in the picker for up to 12 months after sign-in becomes
  required. Their date stops that day, so the owner's rule removes them. Removing them sooner would be
  a new rule.
- Opening an engagement now makes one more database write, on the primary key.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — existing `record_sign_in` and `actor_from_request`; the 12 months in the text is pinned to the API's constant by a test.
Group 2 · Quality / safety            [x] checked — one condition in the query that both the list and the count use; the cutoff is bound.
Group 3 · Architecture / hygiene      [x] checked — no package, table or migration; specs, manual and test script updated.
Group 4 · Process                     [x] checked — design first, red first; the owner's decision recorded; not pushed.
Group 5 · Intuitive UI                [x] checked — both empty states say what to do next.
Group 6 · Signal integrity            [x] checked — "nobody in 12 months" and "no match" differ; neither says nobody ever signed in.
Group 7 · Auth & session integrity    [x] checked — the sign-in role is recorded, not the lowered one; demo headers still cannot refresh a person a token proved.

Tests added:           test_participants.py (+6), picker-window.test.ts (1), people.spec.ts (+1)
Mutation-checked:      yes — 20 (13 API, 7 web); all fail, baselines green before and after, sha256 restored.
Fixtures re-pinned:    KG fixture rebuilt.
Gates run:             2026-12-29 on 8f08b72 + this change.
                         API     691 passed, 2 skipped (685 and 2 before), three shards; "LIVE OLLAMA TEST: NOT RUN", "RESTART TEST NOT RUN"
                         web     npm test: 300 passed (299 before)
                         tsc --noEmit: 0   lint: 14 errors, 8 warnings (ratchet 14)
                         production build: ok, with test:e2e:production 10 passed
                         ruff 0.15.20  check: All checks passed!   format --check: 200 files already formatted
                         e2e     --workers=1, both projects: 61 passed in 6.2 min (60 before), Fuseki restarted first.
                         burndown: MATCH
                         Not checked by CI.
```

## Pass 3 — findings: 0

Scope: PB-105 against this design, by reading the change in `engagements_router.py`. The sign-off above is for this design's own work and is not repeated.

`list_people`, `PICKER_WINDOW` and the recording of `last_seen_at` are untouched.

Run for this pass on 2026-12-30: 16 API test files that guard these designs, 185 passed; ruff 0.15.20 check and format clean. Not checked by CI.
