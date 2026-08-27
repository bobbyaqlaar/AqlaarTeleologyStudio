# U4 Demo chrome — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Strip lab chrome: SSO header is name + sign out; unsigned role radio is not labeled “Dev”; required mode cannot impersonate; sidebar is not iteration-gated; list page drops the README-style intro card.

**Architecture:** `RoleSwitcher` still calls `setRole` when unsigned and `NEXT_PUBLIC_OTS_AUTH_MODE !== "required"`. SSO session menu is Sign out only. Sidebar always links nav items. List page keeps `EngagementList` + legend. Playwright required web gets `NEXT_PUBLIC_OTS_AUTH_MODE=required`. Do not change `setRole` in `role-context`. Do not flip default `OTS_AUTH_MODE`.

**Tech Stack:** React 19, Tailwind token utilities, Node `tsx --test` artifact locks, Playwright env for the `sso-required` webServer.

## Global Constraints

1. GUI later without touching core: do not modify `workspace-load.ts`, `lib/services/*`, `lib/auth/*` (except comments in `session.ts` if they still say “dev switcher”), or `middleware.ts`.
2. Do not flip default `OTS_AUTH_MODE`. Do not start PB-001.
3. Keep copy: "Couldn't load…", "Sign in required", "No engagements yet".
4. No hex/oklch in component classNames. Use token utilities only (`text-primary`, not `text-emerald-500`).
5. Do not delete `setRole`. Optional/off unsigned: role radio stays.
6. Do not change nav hrefs (U6). Do not edit process/ontology URL builders.
7. Spec: `docs/superpowers/specs/2026-08-25-ui-productization-roadmap-design.md` U4.

### Files this slice

| File | Responsibility |
|------|----------------|
| `apps/web/lib/demo-chrome.test.ts` | Artifact lock: no “Dev role switcher”, no `CURRENT_ITERATION` in sidebar, no Consultant workspace card, `setRole` still used |
| `apps/web/components/shell/role-switcher.tsx` | SSO = name/sign out; unsigned radio unlabeled Dev; hide radio when `NEXT_PUBLIC_OTS_AUTH_MODE === "required"` |
| `apps/web/components/shell/app-sidebar.tsx` | Always enable nav links; drop iteration tooltip |
| `apps/web/app/engagements/page.tsx` | Remove Consultant workspace intro section |
| `apps/web/playwright.config.ts` | Required webServer env `NEXT_PUBLIC_OTS_AUTH_MODE=required` |
| `docs/SPECS.md` + roadmap spec | U4 pointer |

---

### Task 1: Artifact test for demo chrome

**Files:**
- Create: `apps/web/lib/demo-chrome.test.ts`

**Interfaces:**
- Consumes: none
- Produces: source locks for U4 chrome

- [ ] **Step 1: Write the failing test**

Create `apps/web/lib/demo-chrome.test.ts`:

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

test("RoleSwitcher SSO is name and sign out; no Dev label; setRole kept; required hides radio", () => {
  const body = src("components/shell/role-switcher.tsx");
  assert.doesNotMatch(body, /Dev role switcher/);
  assert.match(body, /setRole/);
  assert.match(body, /Sign out/);
  assert.match(body, /NEXT_PUBLIC_OTS_AUTH_MODE/);
  assert.match(body, /!== "required"/);
  assert.doesNotMatch(body, HEX_OR_OKLCH);
  assert.doesNotMatch(body, /text-emerald-500/);
});

test("sidebar is not iteration-gated", () => {
  const sidebar = src("components/shell/app-sidebar.tsx");
  assert.doesNotMatch(sidebar, /CURRENT_ITERATION/);
  assert.doesNotMatch(sidebar, /Available in iteration/);
  assert.match(sidebar, /ENGAGEMENT_NAV/);
});

test("list page has no Consultant workspace README banner", () => {
  const page = src("app/engagements/page.tsx");
  assert.doesNotMatch(page, /Consultant workspace/);
  assert.match(page, /EngagementList/);
});
```

- [ ] **Step 2: Run test to verify it fails**

Run:

```bash
cd apps/web && npm test -- lib/demo-chrome.test.ts
```

Expected: FAIL on `/Dev role switcher/` (`doesNotMatch` fails because the string is still present). If it passes, stop and ask.

- [ ] **Step 3: Commit**

```bash
git add apps/web/lib/demo-chrome.test.ts
git commit -m "test(ui): lock demo chrome off RoleSwitcher sidebar and list"
```

---

### Task 2: RoleSwitcher, sidebar, list, Playwright env

**Files:**
- Modify: `apps/web/components/shell/role-switcher.tsx`
- Modify: `apps/web/components/shell/app-sidebar.tsx`
- Modify: `apps/web/app/engagements/page.tsx`
- Modify: `apps/web/playwright.config.ts`

**Interfaces:**
- Consumes: Task 1 test
- Produces: `demoRoleAllowed = !session && process.env.NEXT_PUBLIC_OTS_AUTH_MODE !== "required"`

- [ ] **Step 1: Replace RoleSwitcher**

Replace `apps/web/components/shell/role-switcher.tsx` with:

```tsx
"use client";

import { ChevronDown, LogIn, LogOut, ShieldCheck, UserCog, Users } from "lucide-react";
import { buttonVariants } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { useRole } from "@/lib/context/role-context";
import type { UserRole } from "@/lib/types";
import { cn } from "@/lib/utils";

export function RoleSwitcher(): React.ReactNode {
  const { role, setRole, session, signIn, signOut } = useRole();
  const demoRoleAllowed =
    !session && process.env.NEXT_PUBLIC_OTS_AUTH_MODE !== "required";

  return (
    <DropdownMenu>
      <DropdownMenuTrigger
        className={cn(buttonVariants({ variant: "outline", size: "sm" }), "gap-2")}
      >
        {session ? (
          <>
            <ShieldCheck className="size-4 text-primary" />
            <span className="hidden sm:inline">{session.name}</span>
          </>
        ) : demoRoleAllowed ? (
          <>
            {role === "consultant" ? (
              <UserCog className="size-4" />
            ) : (
              <Users className="size-4" />
            )}
            <span className="hidden capitalize sm:inline">{role}</span>
          </>
        ) : (
          <>
            <LogIn className="size-4" />
            <span className="hidden sm:inline">Sign in</span>
          </>
        )}
        <ChevronDown className="size-3 opacity-60" />
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-56">
        {session ? (
          <DropdownMenuItem onClick={() => signOut()}>
            <LogOut className="size-4" />
            Sign out
          </DropdownMenuItem>
        ) : (
          <>
            {demoRoleAllowed ? (
              <>
                <DropdownMenuRadioGroup
                  value={role}
                  onValueChange={(value) => setRole(value as UserRole)}
                >
                  <DropdownMenuLabel>Role</DropdownMenuLabel>
                  <DropdownMenuSeparator />
                  <DropdownMenuRadioItem value="consultant">
                    Consultant
                  </DropdownMenuRadioItem>
                  <DropdownMenuRadioItem value="stakeholder">
                    Stakeholder
                  </DropdownMenuRadioItem>
                </DropdownMenuRadioGroup>
                <DropdownMenuSeparator />
              </>
            ) : null}
            <DropdownMenuItem onClick={() => signIn()}>
              <LogIn className="size-4" />
              Sign in with SSO
            </DropdownMenuItem>
          </>
        )}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
```

- [ ] **Step 2: Drop iteration gating in the sidebar**

In `apps/web/components/shell/app-sidebar.tsx`:

1. Remove `CURRENT_ITERATION` from the `navigation` import. Keep `ENGAGEMENT_NAV` and `NavItem`.
2. Replace `SidebarNavItem` so every item is a link (no `enabled` / iteration tooltip):

```tsx
function SidebarNavItem({
  item,
  engagementId,
  pathname,
  collapsed,
}: {
  item: NavItem | { id: string; label: string; href: () => string; icon: NavItem["icon"]; iteration?: number };
  engagementId?: string;
  pathname: string;
  collapsed: boolean;
}): React.ReactNode {
  const href = engagementId ? item.href(engagementId) : item.href("");
  const active = pathname === href || pathname.startsWith(`${href}/`);
  const Icon = item.icon;

  return (
    <Link href={href} aria-current={active ? "page" : undefined}>
      <div
        className={cn(
          "flex items-center gap-3 rounded-lg px-3 py-2 text-sm transition-colors",
          active &&
            "bg-sidebar-accent text-sidebar-accent-foreground font-medium",
          !active && "hover:bg-sidebar-accent/60",
        )}
      >
        <Icon className="size-4 shrink-0" />
        {!collapsed ? <span className="truncate">{item.label}</span> : null}
      </div>
    </Link>
  );
}
```

If `Tooltip` / `TooltipContent` / `TooltipTrigger` become unused, remove those imports.

Do **not** change `navItems` href mapping or `ENGAGEMENT_NAV` hrefs.

- [ ] **Step 3: Cut the list README banner**

Replace `apps/web/app/engagements/page.tsx` with:

```tsx
import { AppShell } from "@/components/shell/app-shell";
import { EngagementList } from "@/components/engagements/engagement-list";
import { FunctionUnitLegend } from "@/components/functions/function-unit-legend";

export default function EngagementsPage(): React.ReactNode {
  return (
    <AppShell
      breadcrumbs={[{ label: "Engagements" }]}
      title="Engagements"
    >
      <div className="mx-auto max-w-7xl space-y-6">
        <EngagementList />
        <FunctionUnitLegend />
      </div>
    </AppShell>
  );
}
```

- [ ] **Step 4: Required Playwright web sees required auth mode**

In `apps/web/playwright.config.ts`, in the `npm run dev -- -p 3101` `webServer` `env` object, add `NEXT_PUBLIC_OTS_AUTH_MODE: "required"` next to `NEXT_PUBLIC_OTS_API_URL`. Do not change API `OTS_AUTH_MODE` defaults.

- [ ] **Step 5: Run tests**

```bash
cd apps/web && npm test
```

Expected: PASS (including `demo-chrome`).

- [ ] **Step 6: Commit**

```bash
git add apps/web/components/shell/role-switcher.tsx \
  apps/web/components/shell/app-sidebar.tsx \
  apps/web/app/engagements/page.tsx \
  apps/web/playwright.config.ts
git commit -m "feat(ui): strip demo chrome from header, nav, and list"
```

---

### Task 3: SPECS pointer + verify

**Files:**
- Modify: `docs/SPECS.md` (UX row only)
- Modify: `docs/superpowers/specs/2026-08-25-ui-productization-roadmap-design.md` (real `## U4 detail` heading, not fenced)

- [ ] **Step 1: UX row**

Append to the existing UX cell (keep tokens, NamedStateFrame, AppHeader, wordmark): `; unsigned role radio unlabeled Dev; SSO header name + sign out; no CURRENT_ITERATION gate`

- [ ] **Step 2: Real U4 heading after U3 detail**

```markdown
## U4 detail (demo chrome)

**Files:** `RoleSwitcher` SSO = name + Sign out. Unsigned optional/off: Role radio (not “Dev”); still `setRole`. `NEXT_PUBLIC_OTS_AUTH_MODE=required` hides the radio. Sidebar always enabled. List drops Consultant workspace card. Do not flip default `OTS_AUTH_MODE`. Do not delete `setRole`.
```

- [ ] **Step 3:** `cd apps/web && npm test` — PASS

- [ ] **Step 4: Commit**

```bash
git add docs/SPECS.md docs/superpowers/specs/2026-08-25-ui-productization-roadmap-design.md
git commit -m "docs: point demo chrome at RoleSwitcher and ungated nav"
```

---

## Manual verify (controller, after Task 3)

1. Optional/off unsigned: header Role radio (Consultant / Stakeholder), no “Dev”.
2. Required unsigned (`NEXT_PUBLIC_OTS_AUTH_MODE=required`): Sign in only, no role radio.
3. SSO session: name + Sign out only.
4. `/engagements`: no Consultant workspace card; all sidebar items clickable.
