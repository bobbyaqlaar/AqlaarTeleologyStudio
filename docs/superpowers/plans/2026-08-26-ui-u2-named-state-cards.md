# U2 Named-state cards — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Give auth, error, empty, and loading the same editorial frame (serif title, more air, token colors) so the four list states and one workspace named state stay distinct without touching load/auth/fetch.

**Architecture:** One presentational `NamedStateFrame` owns layout and tone classes. `AuthRequiredState`, `LoadFailedState`, `WorkspaceLoadingState`, list empty, and the engagement error boundary compose it. `WorkspaceLoadSwitch` keeps the same `kind` branches; it only restyles loading via the frame. List **ready** loading stays the existing Skeleton grid (not a named-state card).

**Tech Stack:** React 19, Tailwind v4 token utilities (`font-heading`, `bg-card`, `border-border`), Node `tsx --test` artifact locks.

## Global Constraints

1. GUI later without touching core: do not modify `workspace-load.ts`, `lib/services/*`, `lib/auth/*`, or `middleware.ts`.
2. Do not flip default `OTS_AUTH_MODE`. Do not start PB-001.
3. Keep copy: "Couldn't load…", "Sign in required", "Sign in to see engagements", "No engagements yet".
4. No hex/oklch in component classNames. Use token utilities only.
5. Do not add `variant="editorial"` or new `if (kind === …)` branches in services or `WorkspaceLoadSwitch`.
6. Do not restyle `NoBaselinesEmptyState` (nested empty; later slice).
7. Spec: `docs/superpowers/specs/2026-08-25-ui-productization-roadmap-design.md` U2.

### Files this slice

| File | Responsibility |
|------|----------------|
| `apps/web/lib/named-state-cards.test.ts` | Artifact lock: frame slot/tones, token-only classes, contract copy, switch kinds unchanged |
| `apps/web/components/engagements/named-state-frame.tsx` | Shared editorial frame: title serif, air, `data-slot="named-state"` + `data-tone` |
| `apps/web/components/engagements/auth-required-state.tsx` | Compose frame, `tone="auth"` |
| `apps/web/components/engagements/load-failed-state.tsx` | Compose frame, `tone="error"` |
| `apps/web/components/engagements/workspace-load-switch.tsx` | `WorkspaceLoadingState` composes frame; kind mapping unchanged |
| `apps/web/components/engagements/engagement-list.tsx` | Empty composes frame; list loading stays Skeleton |
| `apps/web/app/engagements/[id]/error.tsx` | Error boundary uses `LoadFailedState` (same frame, keep its copy) |
| `docs/SPECS.md` | UX row: named-state cards live on `NamedStateFrame` |

**Tone vs layout (locked):**

| Tone | Who | Outer | Card |
|------|-----|-------|------|
| `auth` | `AuthRequiredState` | centered `min-h-[40vh]` | dashed `border-border bg-card` |
| `error` | `LoadFailedState` | centered `min-h-[40vh]` | solid `border-border bg-card` |
| `loading` | `WorkspaceLoadingState` | centered `min-h-[40vh]` | solid `border-border bg-card`; title `animate-pulse text-muted-foreground` |
| `empty` | list empty only | in-flow, no `min-h-[40vh]` | dashed `border-border bg-card/40` |

List loading (skeletons) is **not** a `NamedStateFrame` tone. Distinct by construction.

---

### Task 1: Artifact test for named-state cards

**Files:**
- Create: `apps/web/lib/named-state-cards.test.ts`
- Test: `apps/web/lib/named-state-cards.test.ts`

**Interfaces:**
- Consumes: none
- Produces: assertions that `named-state-frame.tsx` exists with `data-slot="named-state"`, `data-tone`, `font-heading`, all four tones; consumers import `NamedStateFrame`; copy strings unchanged; `WorkspaceLoadSwitch` still branches on `kind === "auth"` and `kind === "error"`; no `#` hex or `oklch(` in those GUI files

- [ ] **Step 1: Write the failing test**

Create `apps/web/lib/named-state-cards.test.ts`:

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

test("named-state frame names slot tones and heading font", () => {
  const frame = src("components/engagements/named-state-frame.tsx");
  assert.match(frame, /data-slot="named-state"/);
  assert.match(frame, /data-tone/);
  assert.match(frame, /font-heading/);
  assert.match(frame, /"auth"/);
  assert.match(frame, /"error"/);
  assert.match(frame, /"empty"/);
  assert.match(frame, /"loading"/);
  assert.doesNotMatch(frame, HEX_OR_OKLCH);
});

test("named-state consumers compose NamedStateFrame and keep copy", () => {
  const auth = src("components/engagements/auth-required-state.tsx");
  const failed = src("components/engagements/load-failed-state.tsx");
  const list = src("components/engagements/engagement-list.tsx");
  const loadSwitch = src("components/engagements/workspace-load-switch.tsx");
  const errorPage = src("app/engagements/[id]/error.tsx");

  assert.match(auth, /NamedStateFrame/);
  assert.match(failed, /NamedStateFrame/);
  assert.match(list, /NamedStateFrame/);
  assert.match(loadSwitch, /NamedStateFrame/);
  assert.match(auth, /Sign in to see engagements/);
  assert.match(loadSwitch, /Sign in required/);
  assert.match(failed, /Couldn't load this workspace/);
  assert.match(list, /Couldn't load engagements/);
  assert.match(list, /No engagements yet/);
  assert.match(loadSwitch, /kind === "auth"/);
  assert.match(loadSwitch, /kind === "error"/);
  assert.match(errorPage, /LoadFailedState/);
  assert.match(errorPage, /Could not load engagement/);

  for (const body of [auth, failed, list, loadSwitch, errorPage]) {
    assert.doesNotMatch(body, HEX_OR_OKLCH);
  }
});
```

- [ ] **Step 2: Run test to verify it fails**

Run:

```bash
cd apps/web && npm test -- lib/named-state-cards.test.ts
```

Expected: FAIL. `named-state frame names slot tones and heading font` with `ENOENT` on `named-state-frame.tsx` (file missing). If the test passes, stop and ask.

- [ ] **Step 3: Commit**

```bash
git add apps/web/lib/named-state-cards.test.ts
git commit -m "test(ui): lock named-state frame slot, tones, and copy"
```

---

### Task 2: NamedStateFrame + compose consumers

**Files:**
- Create: `apps/web/components/engagements/named-state-frame.tsx`
- Modify: `apps/web/components/engagements/auth-required-state.tsx`
- Modify: `apps/web/components/engagements/load-failed-state.tsx`
- Modify: `apps/web/components/engagements/workspace-load-switch.tsx` (`WorkspaceLoadingState` body only)
- Modify: `apps/web/components/engagements/engagement-list.tsx` (empty block only; keep Skeleton loading)
- Modify: `apps/web/app/engagements/[id]/error.tsx`

**Interfaces:**
- Consumes: Task 1 test
- Produces: `NamedStateFrame({ tone, title, description?, children? })` with `NamedStateTone = "auth" | "error" | "empty" | "loading"`

- [ ] **Step 1: Create NamedStateFrame**

Create `apps/web/components/engagements/named-state-frame.tsx`:

```tsx
import { cn } from "@/lib/utils";

export type NamedStateTone = "auth" | "error" | "empty" | "loading";

const TONE_CARD: Record<NamedStateTone, string> = {
  auth: "border-dashed border-border bg-card",
  error: "border-border bg-card",
  empty: "border-dashed border-border bg-card/40",
  loading: "border-border bg-card",
};

interface NamedStateFrameProps {
  tone: NamedStateTone;
  title: string;
  description?: string;
  children?: React.ReactNode;
}

export function NamedStateFrame({
  tone,
  title,
  description,
  children,
}: NamedStateFrameProps): React.ReactNode {
  const inline = tone === "empty";

  return (
    <div
      className={cn(
        "flex w-full items-center justify-center",
        inline ? undefined : "min-h-[40vh] px-6",
      )}
    >
      <div
        data-slot="named-state"
        data-tone={tone}
        className={cn(
          "w-full max-w-2xl space-y-4 rounded-xl border p-10 text-center",
          TONE_CARD[tone],
        )}
      >
        <p
          className={cn(
            "font-heading text-xl font-medium",
            tone === "loading" && "animate-pulse text-muted-foreground",
          )}
        >
          {title}
        </p>
        {description ? (
          <p className="text-sm text-muted-foreground">{description}</p>
        ) : null}
        {children ? (
          <div className="flex justify-center pt-2">{children}</div>
        ) : null}
      </div>
    </div>
  );
}
```

- [ ] **Step 2: Compose AuthRequiredState**

Replace `apps/web/components/engagements/auth-required-state.tsx` with:

```tsx
"use client";

import { NamedStateFrame } from "@/components/engagements/named-state-frame";
import { Button } from "@/components/ui/button";
import { useRole } from "@/lib/context/role-context";

interface AuthRequiredStateProps {
  title?: string;
}

export function AuthRequiredState({
  title = "Sign in to see engagements",
}: AuthRequiredStateProps): React.ReactNode {
  const { signIn } = useRole();

  return (
    <NamedStateFrame
      tone="auth"
      title={title}
      description="This workspace requires SSO."
    >
      <Button onClick={() => signIn()}>Sign in with SSO</Button>
    </NamedStateFrame>
  );
}
```

- [ ] **Step 3: Compose LoadFailedState**

Replace `apps/web/components/engagements/load-failed-state.tsx` with:

```tsx
"use client";

import { NamedStateFrame } from "@/components/engagements/named-state-frame";
import { Button } from "@/components/ui/button";

interface LoadFailedStateProps {
  title?: string;
  onRetry: () => void;
}

export function LoadFailedState({
  title = "Couldn't load this workspace",
  onRetry,
}: LoadFailedStateProps): React.ReactNode {
  return (
    <NamedStateFrame
      tone="error"
      title={title}
      description="The API did not return this view. Try again when the service is up."
    >
      <Button variant="outline" onClick={() => onRetry()}>
        Try again
      </Button>
    </NamedStateFrame>
  );
}
```

- [ ] **Step 4: Compose WorkspaceLoadingState only**

In `apps/web/components/engagements/workspace-load-switch.tsx`, add:

```tsx
import { NamedStateFrame } from "@/components/engagements/named-state-frame";
```

Replace `WorkspaceLoadingState` body with:

```tsx
export function WorkspaceLoadingState({
  message,
}: {
  message: string;
}): React.ReactNode {
  return <NamedStateFrame tone="loading" title={message} />;
}
```

Do **not** change `WorkspaceLoadSwitch` `if (loading)` / `kind === "auth"` / `kind === "error"` / children.

- [ ] **Step 5: Compose list empty; keep Skeleton loading**

In `apps/web/components/engagements/engagement-list.tsx`, add:

```tsx
import { NamedStateFrame } from "@/components/engagements/named-state-frame";
```

Replace the empty-state block (`view === "empty"`) with:

```tsx
        <NamedStateFrame
          tone="empty"
          title="No engagements yet"
          description="Create your first engagement to load value stream baselines."
        />
```

Leave the `if (loading)` Skeleton grid unchanged.

- [ ] **Step 6: Compose engagement error boundary**

Replace `apps/web/app/engagements/[id]/error.tsx` with:

```tsx
"use client";

import { AuthRequiredState } from "@/components/engagements/auth-required-state";
import { LoadFailedState } from "@/components/engagements/load-failed-state";
import { isAuthRequiredError } from "@/lib/api/auth-required-error";

interface EngagementErrorPageProps {
  error: Error & { digest?: string };
  reset: () => void;
}

export default function EngagementErrorPage({
  error,
  reset,
}: EngagementErrorPageProps): React.ReactNode {
  if (isAuthRequiredError(error)) {
    return <AuthRequiredState title="Sign in required" />;
  }

  return (
    <LoadFailedState
      title="Could not load engagement"
      onRetry={() => reset()}
    />
  );
}
```

Note: this title stays **"Could not load engagement"** (existing copy), not "Couldn't load this workspace".

- [ ] **Step 7: Run tests to verify they pass**

Run:

```bash
cd apps/web && npm test
```

Expected: PASS. All previous tests plus `named-state-cards` green.

- [ ] **Step 8: Commit**

```bash
git add apps/web/components/engagements/named-state-frame.tsx \
  apps/web/components/engagements/auth-required-state.tsx \
  apps/web/components/engagements/load-failed-state.tsx \
  apps/web/components/engagements/workspace-load-switch.tsx \
  apps/web/components/engagements/engagement-list.tsx \
  apps/web/app/engagements/\[id\]/error.tsx
git commit -m "feat(ui): editorial named-state cards via NamedStateFrame"
```

---

### Task 3: SPECS pointer + verify

**Files:**
- Modify: `docs/SPECS.md` (UX row only)
- Modify: `docs/superpowers/specs/2026-08-25-ui-productization-roadmap-design.md` (add U2 detail; do not change frozen contracts)

**Interfaces:**
- Consumes: Task 2 `NamedStateFrame`
- Produces: docs that point restyle work at `NamedStateFrame`, not `workspace-load.ts`

- [ ] **Step 1: Point SPECS UX row at NamedStateFrame**

In `docs/SPECS.md`, change the UX table cell so it also names named-state cards:

From:

`Dark default + light; visual tokens in `apps/web/app/globals.css` `/* === GUI knobs` (`--gui-forest`, `--gui-gold`, `--gui-paper`, `--gui-ink`, `--font-heading`); dense tables; role-aware edit vs approve; guided stepper`

To:

`Dark default + light; visual tokens in `apps/web/app/globals.css` `/* === GUI knobs`; named states in `NamedStateFrame` (`data-slot="named-state"`); dense tables; role-aware edit vs approve; guided stepper`

- [ ] **Step 2: Add U2 detail to the roadmap spec**

Append after the U1 detail section in `docs/superpowers/specs/2026-08-25-ui-productization-roadmap-design.md`:

```markdown
## U2 detail (named-state cards)

**Files:** `NamedStateFrame` + compose `AuthRequiredState`, `LoadFailedState`, `WorkspaceLoadingState`, list empty, engagement `error.tsx`. List loading stays Skeleton. Do not edit `workspace-load.ts`. Copy unchanged. Tones: auth dashed, error solid, empty dashed muted in-flow, loading pulsed title.
```

- [ ] **Step 3: Run full web tests**

Run:

```bash
cd apps/web && npm test
```

Expected: PASS. Same count as Task 2 plus no new failures.

- [ ] **Step 4: Commit**

```bash
git add docs/SPECS.md docs/superpowers/specs/2026-08-25-ui-productization-roadmap-design.md
git commit -m "docs: point named-state chrome at NamedStateFrame"
```

---

## Manual verify (controller, after Task 3)

Dark + light on `/engagements`:

1. Loading: skeleton cards (list), not a named-state frame.
2. Error (API down): "Couldn't load engagements", gold/forest tokens, serif title, Try again.
3. Auth (required, signed out): "Sign in to see engagements", dashed card, Sign in with SSO.
4. Empty (API up, no rows): "No engagements yet" in-flow under create.
5. One workspace (open an engagement with API down): "Couldn't load this workspace" via the same frame, distinct from list error title.
