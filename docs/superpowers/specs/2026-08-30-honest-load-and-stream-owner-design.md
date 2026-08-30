# Always-honest loads and one stream owner — Design Spec

**Date:** 2026-08-30  
**Status:** Implemented. Plan: `docs/superpowers/plans/2026-08-30-honest-load-and-stream-owner.md`  
**Follows:** UI productization U1–U9; `docs/review-levers.md` 2.3, 4.5, 5.2, 5.3, 6.1, 6.4  
**Does not start:** PB-001. Does not flip default `OTS_AUTH_MODE`.

---

## Goal

One load rule and one stream catalog. A named on-screen state must be reachable by a real HTTP outcome. Process/Ontology hrefs must use a **measured** loaded baseline, never a silent O2C guess.

---

## Locked decisions

| Decision | Choice |
|----------|--------|
| 5xx on panes with named load UI | **Always honest.** Those reads throw. No mock fallback. |
| Stream for Process/Ontology hrefs | **Owner A.** RSC `engagementService.get()` → first `baselineLoaded` stream. Passed into `AppShell`. Sidebar does not call `getProgress`. |
| Unknown stream | No Process/Ontology `<Link>`. Do not emit `/streams/o2c/...` because stream is null. Point the user at Value streams, or disable the item. |
| `getProgress` | Stepper **rings only**. Throws on 401 and 5xx. Auth → Sign in. Error → Couldn't load (nested). |
| Comment reads | `commentService.list` and `commentService.listOpen` throw on 401 and 5xx (sibling of the thread). |
| Create/delete and other writes | May keep `withApiFallback` (no named load card). |
| Look vs this slice | This is a **load-contract** slice. Editing those service methods is required. Do not restyle tokens. |
| Copy | Keep “Couldn't load…”, “Sign in required”, “No comments yet”, “No engagements yet”. |

---

## Problem (current)

Three stream catalogs disagree:

1. `get()` → `valueStreams` where `baselineLoaded` (RSC pages).
2. `getProgress()` → `firstLoadedStream` (sidebar + stepper, two client fetches).
3. `resolvedLoadedStream(null)` → `"o2c"` (first paint and failed load).

Two fetch rules disagree:

- Primary reads (`list` / `get` / `getMatrix` / process `load`) throw on 5xx.
- Comments and `getProgress` mock-fallback on 5xx, so “Couldn't load comments” cannot fire and stepper rings can be seed.

U7 added the comments error card and froze `commentService`. Chrome promised three states; the service still only returns success.

---

## Always honest

If a pane distinguishes **auth / error / empty / ready**, every read that feeds that pane **throws** on 401/403 and on 5xx / unreachable.

| Read | Today | This slice |
|------|--------|------------|
| `engagementService.list` / `get` | Throw | Unchanged |
| `teleologyService.getMatrix` | Throw | Unchanged |
| `processService.load` | Throw | Unchanged |
| `commentService.list` | Mock on 5xx | **Throw** |
| `commentService.listOpen` | Mock on 5xx | **Throw** (review queue sibling) |
| `engagementService.getProgress` | Mock on 5xx | **Throw** |
| `engagementService.create` / `delete` | Mock | Unchanged |

UI-only with API down: those panes show Couldn't load + retry. That is intended.

`workspace-load.ts` helpers stay. They already classify thrown errors. Do not add new kind rules.

---

## One stream owner

### Catalog

```ts
function firstLoadedStream(engagement: Engagement): ValueStreamType | null
```

First stream in existing engagement `valueStreams` order with `baselineLoaded`. One helper. Pages and tests use it. No second list of stream ids.

### Shell

```
AppShell({ engagementId?, loadedStream?: ValueStreamType | null, ... })
  AppSidebar(engagementId, loadedStream)
  AppHeader
    EngagementStepper(engagementId, currentStep, loadedStream)
    actions (page links use workflowStepHref(..., loadedStream))
  main
```

- List / not-found: omit `loadedStream` (no Process/Ontology).
- Engagement pages that already `get()`: pass `firstLoadedStream(engagement)`.
- `null`: baselines not loaded. Process and Ontology are not links to O2C.

### Href rule

`workflowStepHref` / nav `href` for process and ontology:

- `loadedStream` set → `/engagements/:id/streams/:loadedStream/{process|ontology}`.
- `loadedStream` null or omitted → do **not** substitute `"o2c"`. Return the Value streams URL, or the sidebar renders a non-link.

`resolvedLoadedStream(null) === "o2c"` is retired for **link emission**. Stepper and sidebar must not call it with null to build Process/Ontology hrefs.

Teleology “View ontology” uses the same helper and `loadedStream`. Delete the hardcoded `/streams/o2c/ontology`.

### Stepper vs sidebar

- Sidebar: **no** `getProgress`. Hrefs from the `loadedStream` prop only.
- Stepper: still `getProgress` for completion rings, wrapped in `runWorkspaceLoad`. Hrefs from the same `loadedStream` prop, not `progress.firstLoadedStream`.
- `kind === "auth"` → nested Sign in (already).
- `kind === "error"` → nested Couldn't load + retry (new). Initial kind is not `"ok"` while the request is in flight (loading: no fake complete rings).

### Comment thread

Keep `readLoadResult` + `engagementListView`. After `list` throws, 5xx reaches **Couldn't load comments**. Add a request generation (or abort) so a stale target cannot overwrite the new thread.

---

## Hygiene (same slice)

- README, UserManual: drop “Dev role switcher.” Unsigned optional: Role radio. SSO: name + Sign out.
- `playwright.config.ts` required web server: `reuseExistingServer: !process.env.CI` (same as the required API server).
- Remove unused `CURRENT_ITERATION` and `NavItem.iteration` (no runtime consumer after U4).
- Concept picker 401 may keep the Sign in **copy**; do not expand that pane in this slice.

---

## Out of scope

- Live Jira/Salesforce (PB-001).
- Flipping default `OTS_AUTH_MODE`.
- Token / named-state **look**.
- BPMN canvas, matrix cell editors.
- Making every remaining `withApiFallback` throw (writes, AI, solutions extras without a named load card).
- New progress context provider (rejected vs owner A).

---

## Tests (contract, not grep-only)

Must fail if the service still returns mock:

- `commentService.list` 5xx throws; 401 throws.
- `commentService.listOpen` 5xx throws.
- `engagementService.getProgress` 5xx throws.
- `firstLoadedStream` / `workflowStepHref`: P2P-only → P2P process/ontology; null → not O2C process/ontology.
- Teleology page source: no `/streams/o2c/ontology`.
- Sidebar source: no `getProgress`.
- Stepper: `kind === "error"` composes `LoadFailedState` (or equivalent Couldn't load).
- Nested honesty: keep 401 ≠ “No comments yet”; add that 5xx ≠ mock items (throw, not `readFileSync` only).
- Playwright config: required web `reuseExistingServer` is `!process.env.CI`.
- Docs: no “Dev role switcher” in README / UserManual (product pages, not archived specs).

`cd apps/web && npm test` stays the unit gate.

---

## Approve when

1. P2P-only engagement: sidebar Process, stepper Process, teleology View ontology all open P2P. Never O2C because stream was unknown.
2. Required / unsigned: comments 401 = Sign in, not “No comments yet.” Comments 5xx = Couldn't load comments, not seed.
3. Stepper 5xx = Couldn't load, not all-incomplete or seed-complete rings.
4. API down on list still Couldn't load engagements (unchanged).
5. No second stream catalog. No `getProgress` in the sidebar.

---

## Self-review

- No TBD. Always honest + owner A are exclusive of mock-on-5xx for the listed reads and exclusive of silent O2C hrefs.
- `listOpen` is in scope (sibling of `list`). Writes stay mocked.
- `workspace-load.ts` is not restyled; it already handles thrown 5xx.
