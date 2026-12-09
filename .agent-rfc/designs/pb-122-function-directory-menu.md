---
status: active
scope:
  - apps/web/components/shell/function-directory-popover.tsx
  - apps/web/lib/ui/**
  - apps/web/e2e/seed-promote.spec.ts
---
# PB-122 — the functions directory must not destroy the screen

## Problem

Clicking the header's **Enterprise functions directory** replaces the entire
page — header and wizard included — with the app's own error boundary: "This
screen failed to render". Measured in the running app on 2026-12-09, on
`eng-cd10b4c9` (industry `generic`) and again on `eng-513f58ab` (telecom), so it
is engagement-independent and page-independent.

The console names it exactly:

```
Base UI: MenuGroupContext is missing. Menu group parts must be used within
<Menu.Group> or <Menu.RadioGroup>
    at MenuGroupLabel
The above error occurred in the <MenuGroupLabel> component.
It was handled by the <ErrorBoundaryHandler> error boundary.
```

`components/shell/function-directory-popover.tsx:53-56` renders
`DropdownMenuLabel` as a direct child of `DropdownMenuContent`. That wrapper is
Base UI's `MenuPrimitive.GroupLabel` (`components/ui/dropdown-menu.tsx:56-71`),
and Base UI requires a `MenuPrimitive.Group` or `MenuPrimitive.RadioGroup`
ancestor. `DropdownMenuGroup` is defined one function above it (`:52-54`) and is
not used here.

The tree holds exactly two `DropdownMenuLabel` usages, one of each kind:

| Usage | Ancestor | Behaviour |
|---|---|---|
| `components/shell/function-directory-popover.tsx:53` | none | throws on open |
| `components/shell/role-switcher.tsx:65` | `DropdownMenuRadioGroup` (`:61`) | fine, and exercised by the e2e flow's role switch |

Found by plan S14's repaired e2e suite — `seed-promote` was the only spec that
met it, because its "Select first class in the tree" step is
`page.locator("button").filter({ hasText: /.+/ }).first()` and the first
text-bearing button on that page is this header control, not a tree concept.
Measured in the live DOM, the order is `Functions10`, `consultant`,
`Validate data model`, `Technical details (data service)`, then the first
concept. That selector has been wrong since the header gained the control.

## Approach

**One wrapper, and a sweep that keeps it.**

1. `function-directory-popover.tsx` wraps its label in `DropdownMenuGroup`, so
   the label has the context Base UI demands. Nothing else about the popover
   changes: the same label, separator and list, in the same order.
2. `apps/web/lib/ui/menu-group-label.test.ts` sweeps every `.tsx` under
   `apps/web/components` and fails when a `DropdownMenuLabel` is rendered
   outside a `DropdownMenuGroup` or `DropdownMenuRadioGroup`. This is the
   `declared-vs-enforced` half: the rule lives in Base UI's runtime, where it
   only speaks when a user opens the menu, so the repo needs a check that
   speaks at `npm test` instead. The sweep has both controls already in the
   tree — the popover (broken before this change) and the role switcher
   (correct) — so it is proved against real code, not only a planted needle.
3. `e2e/seed-promote.spec.ts` stops clicking "the first button with text" and
   names the concept it means. The spec cannot pass until (1) lands, which is
   why it travels with it rather than with S14.

**Not done here:** the popover is not restyled, the directory's contents are not
changed, and no other menu is touched. `role-switcher.tsx` is already correct
and stays as it is.

## Pillars

- P1 applies — this record precedes the edit; its scope globs name the three
  paths, checked with `pg._any(path, pg.design_scope(text))`.
- P2 applies — searched first: `grep -rn "DropdownMenuLabel" apps/web/components`
  returns exactly two usages, and both are read above. No package is added. The
  change is one JSX wrapper, one test file and one spec selector. KG impact: one
  new tracked file.
- P3 n/a — no command, route, job, hook or LLM call.
- P4 applies — the sweep fails before the fix, naming
  `function-directory-popover.tsx`, and passes after; the browser is the second
  reading, since a static sweep cannot prove the menu opens. Every assertion is
  mutated, each mutation confirmed to have changed the file first.
- P7 applies — React: the label keeps its props and class names; no `any`; the
  wrapper is the same library's own component, not a hand-rolled div, so the
  menu keeps its roles and keyboard behaviour.
- P8 n/a — no telemetry.
- P9 n/a — no orchestration.
- P10 n/a — no LLM call.
- P11 n/a — renders no untrusted content; the directory lists the engagement's
  own function names, as it already did.
- P12 n/a — no credential is read, written or displayed.
- P13 applies — nothing gets weaker. The sweep is a new check and it can fail:
  proved against the real broken file before the fix, against a planted needle,
  and by a mutation that removes the wrapper again. It states how many files it
  walked, so a sweep that collected nothing reads as broken.
- P14 applies — `.agent-rfc/fixtures/knowledge_graph.json` goes stale on one new
  tracked file and is regenerated in the same commit, the file `git add`ed
  first. `apps/web/ci-baseline.json` must not rise: tsc 38, eslint 14 against a
  committed 543 (PB-120 owns that gap).
- P15 applies — the sweep names the file and line it rejects, and the e2e spec
  names the concept it clicks, so a failure says which control it meant.
- P16 applies — there is no fallback to design: the menu either has its group or
  the test fails. The runtime behaviour this removes was itself the failure
  path — an error boundary swallowing the whole screen.

## Deviations

none

## Dependencies

none — no package added; `DropdownMenuGroup` already exists in
`components/ui/dropdown-menu.tsx:52-54` and is already exported.

## Levers

- `guards-must-be-able-to-fail` — the sweep is proved against the real broken
  file, not only a needle.
- `declared-vs-enforced` — Base UI's rule only speaks when a user opens the
  menu; this moves it to `npm test`.
- `test-that-cannot-fail`, `aggregates-name-their-scope` — the sweep states the
  file count it walked and is proved by a planted violation.
- `grep-for-siblings` — both `DropdownMenuLabel` usages in the tree were read
  before the fix, and the correct one is kept as the sweep's positive control.
- `verify-where-it-will-run` — a static sweep cannot prove a menu opens, so the
  fix is also confirmed in the browser, on the engagement that reproduced it.
- `failure-mode-visibility` — the defect's current failure mode is an error
  boundary that hides which control caused it; the sweep names the file instead.
- `no-redundant-artifacts` — one wrapper, no new component, no second label.
- `backlog-discipline` — PB-122 carries the measurement; S14's Pass 13 records
  why the fix is here and not there.
