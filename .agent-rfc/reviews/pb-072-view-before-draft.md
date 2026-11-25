# Review — pb-072-view-before-draft

Design: `.agent-rfc/designs/pb-072-view-before-draft.md`

**Files:** `apps/web/lib/primary-before-draft.ts`, `apps/web/lib/primary-before-draft.test.ts`, `apps/web/lib/draft-stamp.ts`, `apps/web/lib/draft-stamp.test.ts`, `apps/web/lib/api/agent-trigger-service.ts`, `apps/web/components/ontology/ontology-workspace.tsx`, `apps/web/components/process/process-workspace.tsx`

## Pass 1 — findings: 0

- `failure-mode-visibility` — OK. A thrown link draft sets `Link draft failed: …`. A thrown gap analysis sets `Gap analysis failed: …`. Neither path returns null for that failure.
- `when-the-fallback-fails` — OK. `primaryBeforeDraft` returns the process state or the graph while the draft is still running. The draft promise is not awaited inside `runWorkspaceLoad`, so a draft rejection does not set the workspace kind to error.
- `ambiguous-signals` — OK. A finished draft is null. A thrown draft is a message. `claimDraftRun` returns false when a second claim falls inside the window, and that false is not a draft result. An empty proposal list stays null from the trigger, which is a finished call with nothing to show.

A reload within 60 seconds reads the stamp from `localStorage` when the browser has it. A full store keeps the in-memory stamp and does not hide the page. The manual draft buttons are unchanged. The pages were not clicked. Ports 3001 and 8000 did not answer.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — one helper for both screens, one stamp store
Group 2 · Quality / safety            [x] checked
Group 3 · Architecture / hygiene      [x] checked — no new package
Group 4 · Process                     [x] checked — PB-072 archived
Group 5 · Intuitive UI                [x] checked — the graph and the map stay; the warning names the draft
Group 6 · Signal integrity            [x] checked — null, a message, and a refused claim are different
Group 7 · Auth & session integrity    [x] checked — no role change; a consultant still gets the auto draft
```

Gates run: `cd apps/web && npm test` (119 passed). No API files changed. GitHub has not run this main.
