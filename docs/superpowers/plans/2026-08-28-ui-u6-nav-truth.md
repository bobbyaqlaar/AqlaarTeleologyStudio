# U6 Nav truth — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans (this session) or superpowers:subagent-driven-development. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Process and Ontology sidebar links use the same loaded-stream rule as the stepper, so a P2P-only engagement opens P2P process (not hardcoded O2C).

**Architecture:** Lift `firstLoadedStream ?? "o2c"` into `resolvedLoadedStream` + `workflowStepHref` in `navigation.ts`. Stepper imports that helper (no local copy). Sidebar still lists the same items; Process/Ontology `href` takes the resolved stream. Fetch `getProgress` in the sidebar when `engagementId` is set. Do not edit `lib/services/*` or `workspace-load.ts`. Do not add/remove sidebar items.

**Tech Stack:** React 19, Node `tsx --test` unit + artifact locks.

## Global Constraints

1. GUI later without touching core: do not modify `workspace-load.ts`, `lib/services/*`, `lib/auth/*`, or `middleware.ts`.
2. Do not flip default `OTS_AUTH_MODE`. Do not start PB-001.
3. Keep copy: "Couldn't load…", "Sign in required", "No engagements yet".
4. Do not invent a second catalog of stream ids. Reuse stepper fallback (`null` → `"o2c"`).
5. Do not change the sidebar item set (ids/labels stay).
6. Spec: `docs/superpowers/specs/2026-08-25-ui-productization-roadmap-design.md` U6.

### Files this slice

| File | Responsibility |
|------|----------------|
| `apps/web/lib/nav-truth.test.ts` | Unit tests for P2P href + artifact lock that stepper/sidebar share the helper |
| `apps/web/lib/constants/navigation.ts` | `resolvedLoadedStream`, `workflowStepHref`; Process/Ontology hrefs take stream |
| `apps/web/components/shell/engagement-stepper.tsx` | Import `workflowStepHref`; drop local `stepHref` |
| `apps/web/components/shell/app-sidebar.tsx` | Pass loaded stream into Process/Ontology hrefs via `getProgress` |
| roadmap spec | U6 plan pointer |

---

### Task 1: Tests for loaded-stream hrefs

**Files:**
- Create: `apps/web/lib/nav-truth.test.ts`

**Step 1: Write the failing test**

Create `apps/web/lib/nav-truth.test.ts`:

```ts
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { test } from "node:test";
import {
  resolvedLoadedStream,
  workflowStepHref,
} from "./constants/navigation";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");

function src(rel: string): string {
  return readFileSync(join(root, rel), "utf8");
}

test("resolvedLoadedStream matches stepper fallback", () => {
  assert.equal(resolvedLoadedStream(null), "o2c");
  assert.equal(resolvedLoadedStream("p2p"), "p2p");
});

test("process and ontology hrefs use loaded stream", () => {
  assert.equal(
    workflowStepHref("eng-1", "process", "p2p"),
    "/engagements/eng-1/streams/p2p/process",
  );
  assert.equal(
    workflowStepHref("eng-1", "ontology", "p2p"),
    "/engagements/eng-1/streams/p2p/ontology",
  );
  assert.equal(
    workflowStepHref("eng-1", "process", null),
    "/engagements/eng-1/streams/o2c/process",
  );
});

test("stepper and sidebar reuse workflowStepHref; nav process path is not hardcoded o2c", () => {
  const nav = src("lib/constants/navigation.ts");
  const stepper = src("components/shell/engagement-stepper.tsx");
  const sidebar = src("components/shell/app-sidebar.tsx");
  assert.match(nav, /export function resolvedLoadedStream/);
  assert.match(nav, /export function workflowStepHref/);
  assert.match(nav, /streams\/\$\{stream\}\/process/);
  assert.match(nav, /streams\/\$\{stream\}\/ontology/);
  assert.doesNotMatch(nav, /streams\/o2c\/process/);
  assert.doesNotMatch(nav, /streams\/o2c\/ontology/);
  assert.match(stepper, /workflowStepHref/);
  assert.doesNotMatch(stepper, /function stepHref/);
  assert.match(sidebar, /getProgress/);
  assert.match(sidebar, /resolvedLoadedStream|workflowStepHref/);
});
```

**Step 2:** `cd apps/web && npm test` — FAIL (helpers not exported)

**Step 3: Commit**

```bash
git add apps/web/lib/nav-truth.test.ts docs/superpowers/plans/2026-08-28-ui-u6-nav-truth.md
git commit -m "test: lock Process/Ontology href to loaded stream"
```

---

### Task 2: Shared helper + sidebar wiring

**Files:**
- Modify: `apps/web/lib/constants/navigation.ts`
- Modify: `apps/web/components/shell/engagement-stepper.tsx`
- Modify: `apps/web/components/shell/app-sidebar.tsx`

**Step 1: navigation.ts**

Add:

```ts
export function resolvedLoadedStream(
  firstLoadedStream: string | null,
): string {
  return firstLoadedStream ?? "o2c";
}

export function workflowStepHref(
  engagementId: string,
  step: WorkflowStep,
  firstLoadedStream: string | null,
): string {
  const stream = resolvedLoadedStream(firstLoadedStream);
  switch (step) {
    case "streams":
      return `/engagements/${engagementId}/streams`;
    case "process":
      return `/engagements/${engagementId}/streams/${stream}/process`;
    case "ontology":
      return `/engagements/${engagementId}/streams/${stream}/ontology`;
    case "teleology":
      return `/engagements/${engagementId}/teleology`;
    case "connectors":
      return `/engagements/${engagementId}/connectors`;
    case "review":
      return `/engagements/${engagementId}/review`;
    default:
      return `/engagements/${engagementId}`;
  }
}
```

Change `NavItem.href` to `(engagementId: string, loadedStream?: string) => string`.

Process / Ontology entries:

```ts
href: (id, stream = resolvedLoadedStream(null)) =>
  `/engagements/${id}/streams/${stream}/process`,
```

(same for ontology). Keep every other item. Do not add or remove items.

**Step 2: stepper**

Delete local `stepHref`. Import `workflowStepHref`. Call it where `stepHref` was.

**Step 3: sidebar**

When `engagementId` is set, `useEffect` + `engagementService.getProgress` (do not edit the service file). Pass `resolvedLoadedStream(progress?.firstLoadedStream ?? null)` into `item.href(engagementId, stream)` for nav items. Keep the same `ENGAGEMENT_NAV` list.

**Step 4:** `cd apps/web && npm test` — PASS

**Step 5: Commit**

```bash
git add apps/web/lib/constants/navigation.ts apps/web/components/shell/engagement-stepper.tsx apps/web/components/shell/app-sidebar.tsx
git commit -m "feat(ui): point Process and Ontology nav at loaded stream"
```

---

### Task 3: Docs pointer

**Files:**
- Modify: `docs/superpowers/specs/2026-08-25-ui-productization-roadmap-design.md`

**Step 1:** Status line: U6 plan path `docs/superpowers/plans/2026-08-28-ui-u6-nav-truth.md`

**Step 2:** `cd apps/web && npm test` — PASS

**Step 3: Commit**

```bash
git add docs/superpowers/specs/2026-08-25-ui-productization-roadmap-design.md
git commit -m "docs: point nav truth at shared loaded-stream hrefs"
```

---

## Manual verify (controller, after Task 2)

1. Engagement with only P2P loaded: sidebar Process → `/streams/p2p/process`. Stepper Process same URL.
2. No stream loaded: Process/Ontology still fall back to `o2c` (same as today).
3. Sidebar still has the same labels (Overview through Audit trail).
