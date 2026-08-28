# U7 Nested honesty — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans (this session) or superpowers:subagent-driven-development. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Nested panes stop lying: comment 401 is sign-in, not “No comments yet”; stepper 401 is not fake incomplete progress; thesaurus 401 is not “No concepts found.”

**Architecture:** Reuse existing `readLoadResult` / `runWorkspaceLoad` / `isAuthRequiredError` in the nested UI. Do **not** edit `workspace-load.ts`. Do **not** edit `lib/services/*`. Compact `nested` flag on `NamedStateFrame` so auth/error fit a pane (no `min-h-[40vh]`). Keep “No comments yet” and “No concepts found” for real empty.

**Tech Stack:** React 19, existing named-state cards, Node `tsx --test` artifact locks.

## Global Constraints

1. Do not modify `workspace-load.ts`, `lib/services/*`, `lib/auth/*`, or `middleware.ts`.
2. Do not flip default `OTS_AUTH_MODE`. Do not start PB-001.
3. Keep copy: "Couldn't load…", "Sign in required", "No comments yet", "No engagements yet".
4. No hex/oklch in component classNames.
5. Spec: `docs/superpowers/specs/2026-08-25-ui-productization-roadmap-design.md` U7.

### Files this slice

| File | Responsibility |
|------|----------------|
| `apps/web/lib/nested-honesty.test.ts` | Artifact lock: comments/stepper/thesaurus use load helpers; 401 ≠ empty copy |
| `apps/web/components/engagements/named-state-frame.tsx` | Optional `nested` skips `min-h-[40vh]` |
| `apps/web/components/engagements/auth-required-state.tsx` | Pass `nested` |
| `apps/web/components/engagements/load-failed-state.tsx` | Pass `nested` |
| `apps/web/components/comments/comment-thread.tsx` | `readLoadResult` + auth/error vs empty |
| `apps/web/components/shell/engagement-stepper.tsx` | `runWorkspaceLoad` around `getProgress` |
| `apps/web/components/ontology/thesaurus-panel.tsx` | 401 → auth, not empty |
| `apps/web/components/process-model/concept-picker.tsx` | 401 → auth, not silent empty |
| roadmap spec | U7 plan pointer |

---

### Task 1: Artifact test

**Files:**
- Create: `apps/web/lib/nested-honesty.test.ts`

**Step 1: Write the failing test**

```ts
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { test } from "node:test";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");

function src(rel: string): string {
  return readFileSync(join(root, rel), "utf8");
}

const HEX_OR_OKLCH = /#[0-9a-fA-F]{3,8}|oklch\(/;

test("comment thread uses readLoadResult; 401 is auth not empty-only", () => {
  const body = src("components/comments/comment-thread.tsx");
  assert.match(body, /readLoadResult/);
  assert.match(body, /AuthRequiredState/);
  assert.match(body, /Sign in required/);
  assert.match(body, /No comments yet/);
  assert.match(body, /engagementListView/);
  assert.doesNotMatch(body, HEX_OR_OKLCH);
});

test("stepper classifies getProgress via runWorkspaceLoad", () => {
  const body = src("components/shell/engagement-stepper.tsx");
  assert.match(body, /runWorkspaceLoad/);
  assert.match(body, /getProgress/);
  assert.match(body, /AuthRequiredState|Sign in required/);
  assert.doesNotMatch(body, HEX_OR_OKLCH);
});

test("thesaurus 401 is auth not No concepts found", () => {
  const panel = src("components/ontology/thesaurus-panel.tsx");
  const picker = src("components/process-model/concept-picker.tsx");
  assert.match(panel, /isAuthRequiredError/);
  assert.match(panel, /AuthRequiredState|Sign in required/);
  assert.match(panel, /No concepts found/);
  assert.match(picker, /isAuthRequiredError/);
  assert.doesNotMatch(panel, HEX_OR_OKLCH);
  assert.doesNotMatch(picker, HEX_OR_OKLCH);
});

test("workspace-load primary helpers stay in workspace-load.ts", () => {
  const load = src("lib/api/workspace-load.ts");
  assert.match(load, /export async function runWorkspaceLoad/);
  assert.match(load, /export async function readLoadResult/);
});
```

**Step 2:** `cd apps/web && npm test` — FAIL

**Step 3: Commit**

```bash
git add apps/web/lib/nested-honesty.test.ts docs/superpowers/plans/2026-08-29-ui-u7-nested-honesty.md
git commit -m "test: lock nested 401 away from fake empty copy"
```

---

### Task 2: Nested named-state + wire comments, stepper, thesaurus

**Files:** listed above (except test + spec)

**Step 1: NamedStateFrame `nested?: boolean`**

When `nested` or `tone === "empty"`, skip `min-h-[40vh]`. Nested card uses `p-4` not `p-10`. Pass `nested` through `AuthRequiredState` and `LoadFailedState`.

**Step 2: CommentThread**

`readLoadResult(() => commentService.list(...))`. `engagementListView` for auth / error / empty / ready. Auth: `<AuthRequiredState nested title="Sign in required" />`. Error: `<LoadFailedState nested title="Couldn't load comments" onRetry={...} />`. Empty: keep “No comments yet.” Do not change `commentService`.

**Step 3: EngagementStepper**

Wrap `getProgress` in `runWorkspaceLoad`. On `kind === "auth"` render nested `AuthRequiredState` titled “Sign in required” instead of fake incomplete steps. Do not change `engagementService`.

**Step 4: ThesaurusPanel + ConceptPicker**

On catch, `isAuthRequiredError` → auth UI (nested `AuthRequiredState` / “Sign in required”). “No concepts found” only when not auth and not error. Do not change `ontology-service.ts`.

**Step 5:** `cd apps/web && npm test` — PASS

**Step 6: Commit**

```bash
git add apps/web/components/engagements/named-state-frame.tsx apps/web/components/engagements/auth-required-state.tsx apps/web/components/engagements/load-failed-state.tsx apps/web/components/comments/comment-thread.tsx apps/web/components/shell/engagement-stepper.tsx apps/web/components/ontology/thesaurus-panel.tsx apps/web/components/process-model/concept-picker.tsx
git commit -m "feat(ui): show sign-in for nested 401 instead of empty"
```

---

### Task 3: Docs pointer

**Files:**
- Modify: `docs/superpowers/specs/2026-08-25-ui-productization-roadmap-design.md`

**Step 1:** Status line → U7 plan `docs/superpowers/plans/2026-08-29-ui-u7-nested-honesty.md`

**Step 2:** `cd apps/web && npm test` — PASS

**Step 3: Commit**

```bash
git add docs/superpowers/specs/2026-08-25-ui-productization-roadmap-design.md
git commit -m "docs: point nested honesty at comment 401 vs empty"
```

---

## Manual verify (controller, after Task 2)

1. Required/unsigned: open process, select a step → comments show Sign in required, not “No comments yet.”
2. Stepper on a workspace: 401 → Sign in required, not all-incomplete rings.
3. Thesaurus search while unsigned required: Sign in, not “No concepts found.”
4. Signed-in empty thread still says “No comments yet.”
