# Review — pb-058-denied-vs-missing

Design: `.agent-rfc/designs/pb-058-denied-vs-missing.md`

**Files:** `apps/web/lib/engagement/engagement-error-kind.ts`, `apps/web/lib/engagement/engagement-error-kind.test.ts`, `apps/web/lib/engagement/require-engagement.ts`, `apps/web/app/engagements/[id]/error.tsx`, and the engagement pages that load an engagement by id, including the stream detail page.

## Pass 1 — findings: 0

- `denied-vs-missing` — OK. A 404 is `missing` and calls `notFound()`, which links back to engagements. A 403 is `denied` and says "You cannot see this" without a retry. A 401 is `auth`. A 503 is `failed` and keeps "Could not load engagement". An unloaded baseline is `unloaded`, not `missing`.
- The membership gate still returns one 404 for a missing engagement and a non-participant. That 404 is not labelled denied, so a guessed id is not confirmed.
- The engagement pages and the not-found screen were not clicked.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — one kind function and one requireEngagement
Group 2 · Quality / safety            [x] checked
Group 3 · Architecture / hygiene      [x] checked — no new package
Group 4 · Process                     [x] checked — PB-058 archived
Group 5 · Intuitive UI                [x] checked — missing and denied link back; only a failed load retries
Group 6 · Signal integrity            [x] checked — 404, 403, 401, and other failures stay distinct; an unloaded baseline is not "does not exist"
Group 7 · Auth & session integrity    [x] checked — 401 stays sign-in; the membership 404 is unchanged
```

Gates run: `cd apps/web && npm test` (150 passed). The screens were not clicked. GitHub has not run this main.
