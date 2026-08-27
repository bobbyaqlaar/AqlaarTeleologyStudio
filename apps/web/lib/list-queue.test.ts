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
