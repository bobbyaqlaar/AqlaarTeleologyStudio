# U5 List as queue — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans (this session shows the list UI) or superpowers:subagent-driven-development. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make `/engagements` a scan-able queue: one muted intro, compact rows, Delete in overflow. Create / open / delete APIs stay unchanged.

**Architecture:** Page owns one intro sentence. `EngagementList` is a vertical stack of rows (not a 3-col fat-card grid). `EngagementCard` keeps confirm `Dialog` + `engagementService.delete`; Delete moves into `DropdownMenu` (`aria-label="More actions"`). Open stays a visible primary link. Row names use Geist (`p.font-medium`), not `CardTitle` (serif). Do not edit `lib/services/*`, `workspace-load.ts`, or auth.

**Tech Stack:** React 19, Tailwind token utilities, Node `tsx --test` artifact locks.

## Global Constraints

1. GUI later without touching core: do not modify `workspace-load.ts`, `lib/services/*`, `lib/auth/*`, or `middleware.ts`.
2. Do not flip default `OTS_AUTH_MODE`. Do not start PB-001.
3. Keep copy: "Couldn't load…", "Sign in required", "No engagements yet".
4. No hex/oklch in component classNames.
5. Keep e2e contracts: `New engagement`, `Open engagement`. Confirm dialog copy stays.
6. Do not change nav hrefs (U6).
7. Spec: `docs/superpowers/specs/2026-08-25-ui-productization-roadmap-design.md` U5.

### Files this slice

| File | Responsibility |
|------|----------------|
| `apps/web/lib/list-queue.test.ts` | Artifact lock: intro, overflow Delete, row layout |
| `apps/web/app/engagements/page.tsx` | One muted intro |
| `apps/web/components/engagements/engagement-list.tsx` | Vertical queue; compact skeletons; drop duplicate auth `h2` |
| `apps/web/components/engagements/engagement-card.tsx` | Row chrome; Delete in overflow; keep dialog + service |
| roadmap spec | U5 plan pointer |

---

### Task 1: Artifact test for list as queue

**Files:**
- Create: `apps/web/lib/list-queue.test.ts`

**Step 1: Write the failing test**

Create `apps/web/lib/list-queue.test.ts`:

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

test("list page has one muted intro and no second title", () => {
  const page = src("app/engagements/page.tsx");
  assert.match(page, /Create, open, and manage client workspaces\./);
  assert.match(page, /text-muted-foreground/);
  assert.match(page, /EngagementList/);
});

test("list is a vertical queue, not a fat-card grid", () => {
  const list = src("components/engagements/engagement-list.tsx");
  assert.doesNotMatch(list, /md:grid-cols-2/);
  assert.match(list, /h-16/);
  assert.doesNotMatch(list, /<h2[^>]*>\s*Engagements/);
  assert.doesNotMatch(list, HEX_OR_OKLCH);
});

test("engagement row puts Delete in overflow and keeps Open + service delete", () => {
  const card = src("components/engagements/engagement-card.tsx");
  assert.match(card, /data-slot="engagement-row"/);
  assert.match(card, /DropdownMenu/);
  assert.match(card, /aria-label="More actions"/);
  assert.match(card, /variant="destructive"/);
  assert.match(card, /Open engagement/);
  assert.match(card, /engagementService\.delete/);
  assert.doesNotMatch(card, /variant="outline"[\s\S]{0,220}Delete/);
  assert.doesNotMatch(card, /CardTitle/);
  assert.doesNotMatch(card, HEX_OR_OKLCH);
});
```

**Step 2:** `cd apps/web && npm test` — FAIL (files not yet updated)

**Step 3: Commit**

```bash
git add apps/web/lib/list-queue.test.ts docs/superpowers/plans/2026-08-28-ui-u5-list-queue.md
git commit -m "test: lock list as scan-able queue with overflow Delete"
```

---

### Task 2: Intro, rows, overflow Delete

**Files:**
- Modify: `apps/web/app/engagements/page.tsx`
- Modify: `apps/web/components/engagements/engagement-list.tsx`
- Modify: `apps/web/components/engagements/engagement-card.tsx`

**Step 1: Page intro**

In `page.tsx`, above `EngagementList`, add one muted sentence:

```tsx
<p className="text-sm text-muted-foreground">
  Create, open, and manage client workspaces.
</p>
```

Keep `EngagementList` + `FunctionUnitLegend`. Do not add a second `h1`.

**Step 2: List as queue**

- Loading: `flex flex-col gap-2` with 3× `h-16` skeletons (not `h-48` / `md:grid-cols-2`).
- Auth: drop the extra `<h2>Engagements</h2>`. Keep `AuthRequiredState`.
- Ready list: same `flex flex-col gap-2` stack. Keep count toolbar + `CreateEngagementDialog`.
- Empty: keep `NamedStateFrame` "No engagements yet".

**Step 3: Row + overflow**

Restyle `EngagementCard` as a compact row:

- `Card` with `data-slot="engagement-row"`, `size="sm"`, `py-0`.
- Single `CardContent` row: name (`p.font-medium`, Geist — **not** `CardTitle`), client, status `Badge`, baseline count, `Open engagement` link, overflow when `canEdit`.
- Overflow: `DropdownMenuTrigger` `aria-label="More actions"`, `MoreHorizontal`, `DropdownMenuItem variant="destructive"` labeled `Delete` that opens the existing confirm `Dialog`.
- Keep dialog copy and `engagementService.delete`. Keep `Open engagement` visible.
- Drop description block and calendar meta from the row (scan-able).

**Step 4:** `cd apps/web && npm test` — PASS

**Step 5: Commit**

```bash
git add apps/web/app/engagements/page.tsx apps/web/components/engagements/engagement-list.tsx apps/web/components/engagements/engagement-card.tsx
git commit -m "feat(ui): list engagements as compact queue with overflow Delete"
```

---

### Task 3: Docs pointer

**Files:**
- Modify: `docs/superpowers/specs/2026-08-25-ui-productization-roadmap-design.md`

**Step 1:** Status line: U5 plan path `docs/superpowers/plans/2026-08-28-ui-u5-list-queue.md`

**Step 2:** `cd apps/web && npm test` — PASS

**Step 3: Commit**

```bash
git add docs/superpowers/specs/2026-08-25-ui-productization-roadmap-design.md
git commit -m "docs: point list queue at overflow Delete and row layout"
```

---

## Manual verify (controller, after Task 2)

1. `/engagements`: one intro sentence; serif header title still "Engagements".
2. Rows stack vertically. Open is visible. Delete is behind More actions.
3. Create still works (`New engagement`). Confirm-delete still works.
4. Empty / error / auth named states unchanged.
