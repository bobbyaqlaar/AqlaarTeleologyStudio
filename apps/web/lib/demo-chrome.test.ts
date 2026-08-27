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

