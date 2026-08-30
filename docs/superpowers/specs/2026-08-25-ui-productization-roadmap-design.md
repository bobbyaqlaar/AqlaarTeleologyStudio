# UI productization roadmap — Design Spec

**Date:** 2026-08-25  
**Status:** U1–U9 shipped. Follow-on: `docs/superpowers/specs/2026-08-30-honest-load-and-stream-owner-design.md`  
**Backlog:** Follow-on to PB-046 (named load states). No new PB until U1 is planned.  
**Builds on:** `WorkspaceLoadSwitch` / `workspace-load.ts`; `AuthRequiredState`; `LoadFailedState`; `AppShell`; `globals.css` tokens; Playwright `sso-required` fail-closed  
**Coding gates:** GUI later without touching core logic; one slice at a time; stop+ask if a slice would change load/auth contracts or `OTS_AUTH_MODE` default.

---

## Goal

Ship a **marketable, production-ready UI** in incremental slices. A later look change (palette, type, radius, named-state cards) must not require edits to auth, fetch, or load-kind logic.

---

## Locked decisions

| Decision | Choice |
|----------|--------|
| Look | Editorial: forest + gold, more air on frames. Dark default. Light also retuned. |
| Type | Serif **page titles only** (`--font-heading`). Geist for chrome, tables, buttons, body. |
| Density | Frames + named states editorial. Tables and BPMN stay compact until **U9**. |
| Sequence | U1 → U9 below. Approve each slice before the next. Earlier slices stay if we stop. |
| GUI vs core | Visual knobs live in CSS tokens + presentational chrome. Core load/auth/nav-data files do not take look-and-feel edits. |
| Role switcher | Unsigned optional/off: role radio stays (not labeled “Dev”). SSO session: name + sign out only. Do not delete `setRole`. |
| Auth mode | Do not flip default `OTS_AUTH_MODE`. |
| Connectors | Do not start PB-001 (live Jira/SF). |
| Copy | Keep “Couldn't load…”, “Sign in required”, “No engagements yet” unless a slice’s tests change in the same commit. |

---

## Frozen (every slice)

- 401 is sign-in, not empty or seed.
- Reads that feed a named load UI (`list` / `get` / `getMatrix` / `load` / `commentService.list` / `listOpen` / `getProgress`) throw on 5xx so **Couldn't load** is reachable.
- Failed refresh clears token cookies.
- `sso-required` E2E stays fail-closed if Keycloak is down.
- `--fn-*` function-unit colors stay their own tokens.

---

## GUI vs core (how you restyle later)

**Core — do not edit for look.** Behavior, kinds, and fetch live here:

- `apps/web/lib/api/workspace-load.ts` and `*.test.ts`
- `apps/web/lib/services/*` (except copy strings already owned by UI)
- `apps/web/lib/auth/*`, `apps/web/middleware.ts`
- `engagementListView` / `runWorkspaceLoad` / `workspaceKindForPayload` / `readLoadResult`

**GUI — edit these to change look without touching core:**

- `apps/web/app/globals.css` — **the knob board**. All brand variables in one commented block.
- Presentational chrome: `AppShell`, `AppHeader`, `AppSidebar`, `AuthRequiredState`, `LoadFailedState`, `WorkspaceLoadingState`, list/empty cards, future `PageIntro` if added.
- `WorkspaceLoadSwitch` may **compose** those cards; it must not grow new load rules.

**Rules:**

1. No hex/oklch in component classNames. Use token utilities (`bg-background`, `font-heading`, `text-primary`, `bg-card`).
2. A new look is a token change or a presentational variant prop (`variant="editorial"` is unnecessary if tokens already define the look). Do not add `if (kind === "error")` branches in services.
3. `layout.tsx` may load the heading font and set `--font-heading`. That is GUI.
4. Playwright that asserts **copy** or **roles** stays on core contracts. Visual regression is not required for U1–U6.

Later GUI work: change the knob board (and chrome components if structure changes). Do not open `workspace-load.ts` to “make the error card prettier.”

---

## Slices (incremental approval)

Each slice: spec/plan if needed → implement → you verify the **Approve when** column → next slice.

| Slice | Ships | Does not touch | Approve when |
|-------|--------|----------------|--------------|
| **U1 Tokens** | Editorial variables in `globals.css`; `--font-heading` serif; `:root` + `.dark` | Logic, copy, chrome structure | Change a variable in CSS → list + shell follow |
| **U2 Named-state cards** | Editorial layout of auth/error/empty/loading using tokens | `workspace-load.ts`, service throw/fallback | Four list states + one workspace still distinct |
| **U3 Shell type** | Serif `AppHeader` title, wordmark uses tokens | Nav hrefs, RoleSwitcher | One title, not two; light + dark |
| **U4 Demo chrome** | SSO header = name/sign out; unsigned role radio unlabeled “Dev”; drop `CURRENT_ITERATION` gating; cut list README banner | `setRole` / optional-mode switching | Required: no impersonation. Optional: still switch stakeholder |
| **U5 List as queue** | One intro; Delete in overflow; scan-able cards/rows | Create/open/delete APIs | Create, open, delete still work |
| **U6 Nav truth** | Process/Ontology href uses loaded stream (same rule as stepper) | Item set in the sidebar | P2P-only engagement opens P2P process |
| **U7 Nested honesty** | Comments / stepper / thesaurus 401 ≠ fake empty | Primary `runWorkspaceLoad` path | Comment 401 ≠ “No comments yet” |
| **U8 IA** | One journey map (group sidebar or drop duplicate) | Data model | E2E still walks streams → process → teleology → review |
| **U9 Dense surfaces** | Matrix/BPMN **page chrome** only | Canvas, cell editors | Tables still dense and usable |

**Marketable checkpoints**

- After **U6**: client can sit in the shell without seeing a lab.
- After **U7**: nested panes do not lie.
- After **U8**: one navigation story (highest E2E risk; optional stop before it).
- After **U9**: pretty data (last).

**Out of this roadmap:** live Jira/Salesforce; flipping default auth; Chromium `sso-login` skip-as-green (test gate, not chrome).

---

## U1 detail (next implementation, after this spec is approved)

**Files:**

- Modify: `apps/web/app/globals.css` — add a labeled `/* GUI knobs */` block: `--font-heading`, forest/gold (or retune `--background`, `--card`, `--primary`, `--sidebar-*`, `--radius` in both `:root` and `.dark`). Leave `--fn-*` unchanged.
- Modify: `apps/web/app/layout.tsx` — load a serif (e.g. Source Serif 4 or similar next/font) and assign `--font-heading`. Keep Geist as `--font-sans`.
- Do **not** restyle components in U1 beyond tokens already referenced (`font-heading` if unused today, wire header title in U3).

If `--font-heading` is unused in U1, titles will not look serif until U3. That is intended: U1 is the knob board; U3 turns the knobs on in chrome.

**Test:** no new unit tests for CSS. `cd apps/web && npm test` stays green. Manual: dark + light, list page still readable.
## U2 detail (named-state cards)

**Files:** `NamedStateFrame` + compose `AuthRequiredState`, `LoadFailedState`, `WorkspaceLoadingState`, list empty, engagement `error.tsx`. List loading stays Skeleton. Do not edit `workspace-load.ts`. Copy unchanged. Tones: auth dashed, error solid, empty dashed muted in-flow, loading pulsed title.

---

## U3 detail (shell type)

**Files:** `AppHeader` `h1` uses `font-heading`. Last breadcrumb omitted when its label equals `title`. Sidebar wordmark `data-slot="wordmark"` uses `bg-primary` / `text-sidebar-foreground` (Geist, not serif). Do not edit `navigation.ts` or `RoleSwitcher`.

## U4 detail (demo chrome)

**Files:**

- `RoleSwitcher` SSO = name + Sign out. Unsigned optional/off: Role radio (not “Dev”); still `setRole`. `NEXT_PUBLIC_OTS_AUTH_MODE=required` hides the radio. Sidebar always enabled. List drops Consultant workspace card. Do not flip default `OTS_AUTH_MODE`. Do not delete `setRole`.

## Error handling and testing (roadmap-wide)

- Named-state **copy** is a contract until a slice updates tests in the same change.
- U4 must not break optional-mode `setRole`.
- U6 must reuse stepper’s loaded-stream rule; do not invent a second catalog of stream ids.

---

## Self-review

- No TBD. U2–U9 are sketched on purpose; each gets a short spec/plan when that slice starts.
- GUI/core split does not forbid chrome components from calling `signIn()` — that is presentation wiring, not load classification.
- U1 does not by itself make titles serif; U3 applies `font-heading`. Knob board first so later GUI edits stay in CSS.
