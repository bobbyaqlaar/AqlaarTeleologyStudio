# Review — workshop-journey-remediation

Design: `.agent-rfc/designs/workshop-journey-remediation.md`

**Files:** the design's sixteen scope globs, slice by slice —
`.github/workflows/ci-python-fastapi.yml` and a new frontend job (S4, S5);
`apps/web/components/shell/*` (S6, S12); `apps/web/app/engagements/[id]/review/page.tsx`
(S7, S12); `apps/web/components/alignment/*` and `apps/web/components/reality/*`
(S6, S8); `apps/web/components/initiatives/*` (S10);
`apps/web/components/process/*`, `apps/web/components/process-model/*`,
`apps/web/components/bpmn/*` and `services/api/process_model_router.py` (S9, S11);
`apps/web/components/workshop/*` (S13); `apps/web/e2e/**` and the six
`.agent-rfc/reviews/wizard-step*.md` records (S14);
`services/api/process_router.py` (S15); plus `apps/web/lib/**` and
`services/api/tests/**` throughout.

**No passes yet — this record was opened with the design (S1), before any code.**
S4 adds `## Pass 1 — findings: N`; each later slice adds the next pass in its own
commit and rewrites `## Sign-off` to cover the cumulative state, the way
`.agent-rfc/reviews/wizard-step6-initiatives.md` carries four.

**Standing obligation for every pass, because it is the defect F12 names.**
`~/.agent-framework/docs/validation-checklist.md` Step 2.4 requires that
`keyboard-and-screen-reader-operable`, `works-at-real-viewport-sizes` and
`matches-the-existing-component-language` be **declared** unverifiable with what
was looked at by eye, never marked `[x] checked` by implication. An unchecked
lever and a satisfied one must not read the same way. Each pass also records which
`apps/web/node_modules/next/dist/docs/` guide was read for the code it touched
(next@16.2.9), per `apps/web/AGENTS.md`.

**Baseline the passes are measured against**, run on `e313128` before S4:

```
cd apps/web && npm test                    168 passed, 0 failed
API suite (Postgres + Fuseki up)           397 passed, 0 failed
bash .githooks/process-gate kg check       ✅ 412 files, 166 guardrails, 101 edges
npx tsc --noEmit                           45 errors / 21 files   (S5 ratchet, PB-113)
npm run lint                               543 errors, 8713 warnings (S5 ratchet, PB-113)
GitHub Actions                             has never run this main — ci-python-fastapi.yml
                                           calls a missing eval-ttft-live.yml (S4)
```

**Correction to the design, 2026-12-05 (before any code).** The design's 14
pillar answers were written with a bold id and the verdict in backticks, a form
`gate_models.py:911` cannot parse, so the gate read all 14 as unanswered and the
session-start hook refused the record ("'## Pillars' does not answer P1"). The
answers were rewritten to the form every other design in `.agent-rfc/designs/`
uses — `- P<n> applies|n/a|gap — <why>` — and the fix was verified by calling the
gate's own `check_design` on the file rather than by eye: 0 errors, and
`gate_models.pillar_kinds` returns a verdict for all 14. No pillar answer's
content changed. The same call over every file in `.agent-rfc/designs/` leaves
only the two known owner-only records failing (`agentsmith-2-0-upgrade.md` P1
`TODO`, `governance-enforcement-tenant.md` T-D1 unapproved). This is
`guards-must-be-able-to-fail` applied to the record itself: a design the gate
cannot read is not a design, and it took a hook message rather than a check of
mine to notice.

## Sign-off

Not reached. No slice has landed under this design; the block is written when a
pass finds 0 across all seven groups, per
`~/.agent-framework/docs/validation-checklist.md` Step 4.
