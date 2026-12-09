# Review — pb-122-function-directory-menu

Design: `.agent-rfc/designs/pb-122-function-directory-menu.md`

**Files:** `apps/web/components/shell/function-directory-popover.tsx`,
`apps/web/lib/ui/menu-group-label.test.ts` (new),
`apps/web/e2e/seed-promote.spec.ts`, `.agent-rfc/fixtures/knowledge_graph.json`,
`docs/PRODUCT_BACKLOG.md`.

Next.js guide read, per `apps/web/AGENTS.md` (next@16.2.9):
`01-app/03-api-reference/03-file-conventions/error.md` — the error boundary that
was swallowing this is `app/engagements/[id]/error.tsx`, and the guide confirms a
thrown render error there takes the whole segment, which is what the screenshot
showed.

## Pass 1 — findings: 1

- `guards-must-be-able-to-fail` — OK, and proved against real code rather than a
  needle: the sweep fails on `function-directory-popover.tsx:53` before the fix
  and passes after, with `role-switcher.tsx:65` as a standing positive control
  (its label sits inside `DropdownMenuRadioGroup`, which satisfies Base UI too).
- **finding: my own scope floor was wrong.** The sweep asserted it had walked
  >100 `.tsx` files under `components`; there are **94**. It failed on its own
  bound before it could report the real offender. Lowered to >50 — a sanity
  bound on the walk, not a count to keep in step — with the measured number in a
  comment.
- `verify-where-it-will-run` — OK. A static sweep cannot prove a menu opens, so
  the fix was confirmed in the browser on `eng-cd10b4c9`, the engagement that
  reproduced the crash: the menu opens with its label, all ten functions and the
  "Manage directory in Step 1" link, the page stays intact behind it, and no
  `MenuGroupContext` error appears in the console (the two that remain are
  marked "from an earlier page load").
- `no-redundant-artifacts` — OK. One wrapper, already exported from
  `components/ui/dropdown-menu.tsx:52-54`; no new component, no second label,
  no styling change.

## Pass 2 — findings: 1

- **finding: `seed-promote` still failed, and not on a selector.** With the
  component fixed the spec reached its last step and failed on
  `getByText(/Promoted seed/i)`. The promote had **succeeded** — the API showed
  `equivalentSeeds: ["https://schema.org/Order"]` on "Accept and validate sales
  orders". `ontology-workspace.tsx` keeps a single `banner` state (`:102`,
  `:109-119`), so the async "Link draft failed: …" from the drafting agent
  (`:180`) overwrote "Promoted seed for …" (`:389`). On a machine whose LLM has
  credit the race may never show. The assertion now takes the **Demote**
  control, which is server state rather than a clobberable toast
  (`fixture-truth`: a positive, durable signal). The banner collision itself is
  declared below, unfiled, and owned by nobody.
- `ambiguous-signals` — this is the lever: one slot holds both "your action
  worked" and "a background job failed", and the second silently replaces the
  first.

## Pass 3 — findings: 0

- `gate-integrity` — **7 mutations, each confirmed to have changed the file
  before the run and restored after; none survived.** They cover the fix itself
  (removing the wrapper, and swapping it for a plain `div`), all three
  assertions of the walk (closes not counted, depth test loosened, RadioGroup
  forgotten), the scope floor, and the positive control (role-switcher losing
  its radio group must fail the sweep).
- `declared-vs-enforced` — Base UI's rule only speaks when a user opens the
  menu, and the error boundary then hides which control caused it. The sweep
  says it at `npm test`, naming file and line.
- `grep-for-siblings` — both `DropdownMenuLabel` usages in the tree were read
  before the change; the other one was already correct and is now pinned.
- `small-verified-slices` — the e2e proof: `seed-promote` went from a 5-minute
  timeout to **passing in 22.2s**, making four of the ten chromium specs green
  where S14 left three.
- Group 5 · Intuitive UI — checked where it applies: the menu was opened in a
  real browser and read out of the accessibility tree; its label, list and
  footer link render, and the page behind it is unchanged. Keyboard and
  viewport levers are not claimed — the change adds no control and alters no
  layout.
- Group 7 — n/a. No cookie, session or auth path.

## Sign-off

```
Group 1 · DRY & shared code           [x] checked
Group 2 · Quality / safety            [x] checked
Group 3 · Architecture / hygiene      [x] checked
Group 4 · Process                     [x] checked
Group 5 · Intuitive UI                [x] checked — the menu opened in a real browser on the engagement that crashed; label, ten functions and footer link render, page intact
Group 6 · Signal integrity            [x] checked
Group 7 · Auth & session integrity    [x] n/a — no cookie, bearer or session path touched

Tests added:           apps/web/lib/ui/menu-group-label.test.ts (3)
Mutation-checked:      yes — 7, each confirmed to have changed the file before running and restored after; none survived
Fixtures re-pinned:    .agent-rfc/fixtures/knowledge_graph.json, 431/177/113 -> 432/178/113 (one new test file). apps/web/ci-baseline.json unchanged
Gates run:             2026-12-09 on 9232d48 + this change, .next/dev/types and .next-sso-required cleared first. ci-web.yml's three steps extracted from the workflow, all exit 0: Unit 210 pass / 0 fail (207 before), tsc 38 / 38, eslint 14 / 543. ruff 0.15.20 check clean. kg check 432 / 178 / 113. Playwright: seed-promote PASSES in 22.2s, having been a 5-minute timeout. API suite NOT re-run for this change and not claimed: it changes no Python, and the last reading was 432 at 1af620a
```
