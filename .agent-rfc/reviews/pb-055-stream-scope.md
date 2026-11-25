# Review — pb-055-stream-scope

Design: `.agent-rfc/designs/pb-055-stream-scope.md`

**Files:** `services/api/stream_scope.py`, `services/api/tests/test_stream_scope.py`, `services/api/engagements_router.py`, `services/api/alignment_router.py`, `apps/web/lib/scope/stream-scope.ts`, `apps/web/lib/scope/stream-scope.test.ts`, `apps/web/lib/constants/navigation.ts`, `apps/web/lib/honest-load.test.ts`, `apps/web/lib/services/review-service.ts`, `apps/web/components/workshop/workshop-workspace.tsx`, `apps/web/components/review/review-workspace.tsx`, `apps/web/components/engagements/engagement-card.tsx`, `apps/web/app/engagements/[id]/connectors/page.tsx`

## Pass 1 — findings: 0

- `declared-vs-enforced` — OK. `stream_is_enabled(None, "o2c")` is true. An explicit false is false. `enabled_stream_types` drops `o2c` when that entry is false and keeps `p2p`. Progress skips process and teleology rows whose stream is not in that set. Alignment drops a loaded stream the config marks off. `firstLoadedStream` returns `p2p` when O2C is loaded and disabled. Workshop, review submit, and connectors use the same web check.
- `single-source-of-truth` — OK. The API helper is `stream_is_enabled`. The web helper is `streamIsEnabled`. Both treat a missing flag as on and false as off. Review titles go through `resolveStreamDisplay`, which already prefers the saved label.
- The card tally for no streams is `{ loaded: 0, inScope: 0 }`. It does not substitute 5.
- A bookmarked process or ontology URL for a disabled stream still renders. The stepper does not choose that stream when another enabled stream is loaded. PB-060's thin completion rules are unchanged for streams that stay on.

The screens were not clicked. Port 3001 was not required for these checks.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked — one enabled check on each side
Group 2 · Quality / safety            [x] checked
Group 3 · Architecture / hygiene      [x] checked — no new package
Group 4 · Process                     [x] checked — PB-055 archived; PB-060 stays open
Group 5 · Intuitive UI                [x] checked — off streams leave the workshop lists; labels are the saved names
Group 6 · Signal integrity            [x] checked — off is not a fallback, and 0/0 is not 0/5
Group 7 · Auth & session integrity    [x] checked — no role change
```

Gates run: `pytest services/api/tests/test_stream_scope.py` (3 passed). `cd apps/web && npm test` (135 passed). `ruff check` on the scope module, its test, and the two routers passed. GitHub has not run this main.
