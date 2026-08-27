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

