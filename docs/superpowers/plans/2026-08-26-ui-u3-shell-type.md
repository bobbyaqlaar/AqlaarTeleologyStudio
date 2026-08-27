# U3 Shell type — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Put the page title in serif (`font-heading`) and token-color the sidebar wordmark, without duplicating the same string as both breadcrumb and `h1`.

**Architecture:** `AppHeader` applies `font-heading` to `h1` and drops the last breadcrumb when its label equals `title`. Sidebar wordmark keeps Geist (page titles only are serif) and uses `bg-primary` / `text-sidebar-foreground`. Nav hrefs and `RoleSwitcher` stay untouched.

**Tech Stack:** React 19, Tailwind v4 token utilities, Node `tsx --test` artifact locks.

## Global Constraints

1. GUI later without touching core: do not modify `workspace-load.ts`, `lib/services/*`, `lib/auth/*`, or `middleware.ts`.
2. Do not flip default `OTS_AUTH_MODE`. Do not start PB-001.
3. Keep copy: "Couldn't load…", "Sign in required", "No engagements yet".
4. No hex/oklch in component classNames. Use token utilities only.
5. Do not edit `apps/web/lib/constants/navigation.ts` (nav hrefs). Do not change `RoleSwitcher` behavior or labels.
6. Type lock: serif is **page titles only** (`font-heading` on `AppHeader` `h1`). Wordmark stays Geist.
7. Spec: `docs/superpowers/specs/2026-08-25-ui-productization-roadmap-design.md` U3.

### Files this slice

| File | Responsibility |
|------|----------------|
| `apps/web/lib/shell-type.test.ts` | Artifact lock: `font-heading` on header `h1`, crumb-dedupe, wordmark slot + tokens, RoleSwitcher still imported |
| `apps/web/components/shell/app-header.tsx` | Serif `h1`; hide last crumb when it equals `title` |
| `apps/web/components/shell/app-sidebar.tsx` | Wordmark `data-slot="wordmark"` + sidebar/primary tokens; nav mapping unchanged |
| `docs/SPECS.md` | UX row: page title is `font-heading` on `AppHeader` |
| Roadmap spec | Short U3 detail section |

**One title (locked):** If `title` is set and `breadcrumbs[last].label === title`, render crumbs without that last item. If that leaves zero crumbs, omit `AppBreadcrumbs`. List page today passes both as `"Engagements"` → only the serif `h1` remains.

---

### Task 1: Artifact test for shell type

**Files:**
- Create: `apps/web/lib/shell-type.test.ts`
- Test: `apps/web/lib/shell-type.test.ts`

**Interfaces:**
- Consumes: none
- Produces: assertions on `app-header.tsx` and `app-sidebar.tsx` source

- [ ] **Step 1: Write the failing test**

Create `apps/web/lib/shell-type.test.ts`:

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

test("AppHeader title uses font-heading and drops crumb that duplicates title", () => {
  const header = src("components/shell/app-header.tsx");
  assert.match(header, /<h1 className="[^"]*font-heading/);
  assert.match(header, /lastCrumb\.label === title/);
  assert.match(header, /visibleCrumbs/);
  assert.match(header, /RoleSwitcher/);
  assert.doesNotMatch(header, HEX_OR_OKLCH);
});

test("sidebar wordmark uses token classes and keeps nav import", () => {
  const sidebar = src("components/shell/app-sidebar.tsx");
  assert.match(sidebar, /data-slot="wordmark"/);
  assert.match(sidebar, /bg-primary/);
  assert.match(sidebar, /text-sidebar-foreground/);
  assert.match(sidebar, /from "@\/lib\/constants\/navigation"/);
  assert.match(sidebar, /ENGAGEMENT_NAV/);
  assert.doesNotMatch(sidebar, HEX_OR_OKLCH);
});
```

- [ ] **Step 2: Run test to verify it fails**

Run:

```bash
cd apps/web && npm test -- lib/shell-type.test.ts
```

Expected: FAIL on `font-heading` in the `h1` className (header still has `text-lg font-semibold` without `font-heading`). If it passes, stop and ask.

- [ ] **Step 3: Commit**

```bash
git add apps/web/lib/shell-type.test.ts
git commit -m "test(ui): lock serif AppHeader title and token wordmark"
```

---

### Task 2: Serif title, crumb dedupe, token wordmark

**Files:**
- Modify: `apps/web/components/shell/app-header.tsx`
- Modify: `apps/web/components/shell/app-sidebar.tsx` (wordmark block only; do not change `navItems`, `href`, or `CURRENT_ITERATION` gating)

**Interfaces:**
- Consumes: Task 1 test
- Produces: `visibleCrumbs` derived from `breadcrumbs` + `title`; wordmark `data-slot="wordmark"`

- [ ] **Step 1: Update AppHeader**

Replace `apps/web/components/shell/app-header.tsx` with:

```tsx
import { EngagementStepper } from "@/components/shell/engagement-stepper";
import { RoleSwitcher } from "@/components/shell/role-switcher";
import { ThemeToggle } from "@/components/shell/theme-toggle";
import { AppBreadcrumbs, type BreadcrumbItem } from "@/components/shell/app-breadcrumbs";
import type { WorkflowStep } from "@/lib/types";

interface AppHeaderProps {
  breadcrumbs: BreadcrumbItem[];
  engagementId?: string;
  currentStep?: WorkflowStep;
  title?: string;
  actions?: React.ReactNode;
}

export function AppHeader({
  breadcrumbs,
  engagementId,
  currentStep,
  title,
  actions,
}: AppHeaderProps): React.ReactNode {
  const lastCrumb = breadcrumbs[breadcrumbs.length - 1];
  const crumbDuplicatesTitle =
    title !== undefined &&
    lastCrumb !== undefined &&
    lastCrumb.label === title;
  const visibleCrumbs = crumbDuplicatesTitle
    ? breadcrumbs.slice(0, -1)
    : breadcrumbs;

  return (
    <header className="border-b border-border bg-background/95 backdrop-blur supports-[backdrop-filter]:bg-background/80">
      <div className="flex flex-col gap-3 px-4 py-3 lg:px-6">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <div className="min-w-0 space-y-1">
            {visibleCrumbs.length > 0 ? (
              <AppBreadcrumbs items={visibleCrumbs} />
            ) : null}
            {title ? (
              <h1 className="truncate font-heading text-2xl font-medium tracking-tight">
                {title}
              </h1>
            ) : null}
          </div>
          <div className="flex shrink-0 items-center gap-2">
            {actions}
            <RoleSwitcher />
            <ThemeToggle />
          </div>
        </div>
        {engagementId && currentStep ? (
          <EngagementStepper
            engagementId={engagementId}
            currentStep={currentStep}
          />
        ) : null}
      </div>
    </header>
  );
}
```

- [ ] **Step 2: Token the sidebar wordmark only**

In `apps/web/components/shell/app-sidebar.tsx`, replace the wordmark `div` (the `border-b` header block) with:

```tsx
      <div className="flex items-center justify-between border-b border-sidebar-border px-3 py-3">
        {!collapsed ? (
          <Link
            href="/engagements"
            data-slot="wordmark"
            className="flex items-center gap-2 transition-opacity duration-200 hover:opacity-80"
          >
            <div className="flex size-8 items-center justify-center rounded-lg bg-primary text-primary-foreground">
              <Layers3 className="size-4" />
            </div>
            <div className="min-w-0">
              <p className="truncate text-sm font-semibold leading-tight text-sidebar-foreground">
                Ontology-Teleology Studio
              </p>
              <p className="text-[10px] text-sidebar-foreground/70">OTS</p>
            </div>
          </Link>
        ) : (
          <Link
            href="/engagements"
            data-slot="wordmark"
            aria-label="Ontology-Teleology Studio"
            className="mx-auto flex size-8 items-center justify-center rounded-lg bg-primary text-primary-foreground transition-opacity duration-200 hover:opacity-80"
          >
            <Layers3 className="size-4" />
          </Link>
        )}
      </div>
```

Do **not** change `navItems`, `SidebarNavItem`, or `CURRENT_ITERATION`.

- [ ] **Step 3: Run tests to verify they pass**

Run:

```bash
cd apps/web && npm test
```

Expected: PASS, including both `shell-type` tests.

- [ ] **Step 4: Commit**

```bash
git add apps/web/components/shell/app-header.tsx apps/web/components/shell/app-sidebar.tsx
git commit -m "feat(ui): serif page title and token sidebar wordmark"
```

---

### Task 3: SPECS pointer + verify

**Files:**
- Modify: `docs/SPECS.md` (UX row only)
- Modify: `docs/superpowers/specs/2026-08-25-ui-productization-roadmap-design.md` (add U3 detail as a real heading, not a fenced sample)

**Interfaces:**
- Consumes: Task 2 `font-heading` on `AppHeader`
- Produces: docs that name the header title + wordmark as GUI chrome

- [ ] **Step 1: Point SPECS UX row**

In `docs/SPECS.md`, change the UX table cell so it also names the shell title:

Keep the existing token + `NamedStateFrame` text, and add: page titles use `font-heading` on `AppHeader`; sidebar wordmark uses `data-slot="wordmark"`.

Exact replacement for the UX cell value:

`Dark default + light; visual tokens in `apps/web/app/globals.css` `/* === GUI knobs`; named states in `NamedStateFrame` (`data-slot="named-state"`); page title `font-heading` on `AppHeader`; wordmark `data-slot="wordmark"`; dense tables; role-aware edit vs approve; guided stepper`

- [ ] **Step 2: Add U3 detail as a real spec heading**

Append after the U2 detail section (real markdown, no fences):

```markdown
## U3 detail (shell type)

**Files:** `AppHeader` `h1` uses `font-heading`. Last breadcrumb omitted when its label equals `title`. Sidebar wordmark `data-slot="wordmark"` uses `bg-primary` / `text-sidebar-foreground` (Geist, not serif). Do not edit `navigation.ts` or `RoleSwitcher`.
```

- [ ] **Step 3: Run full web tests**

Run:

```bash
cd apps/web && npm test
```

Expected: PASS.

- [ ] **Step 4: Commit**

```bash
git add docs/SPECS.md docs/superpowers/specs/2026-08-25-ui-productization-roadmap-design.md
git commit -m "docs: point shell type at AppHeader font-heading and wordmark"
```

---

## Manual verify (controller, after Task 3)

Dark + light on `/engagements`:

1. One "Engagements" in the header (serif `h1`). No breadcrumb repeating it.
2. Sidebar wordmark: product name + OTS, primary mark, readable in both themes.
3. `RoleSwitcher` and nav links unchanged.
