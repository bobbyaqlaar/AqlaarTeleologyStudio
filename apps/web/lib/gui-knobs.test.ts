import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { test } from "node:test";

const css = readFileSync(
  join(dirname(fileURLToPath(import.meta.url)), "..", "app", "globals.css"),
  "utf8",
);

test("globals.css GUI knobs block names forest gold paper ink and heading family", () => {
  assert.match(css, /\/\* === GUI knobs/);
  assert.match(css, /--gui-forest:/);
  assert.match(css, /--gui-gold:/);
  assert.match(css, /--gui-paper:/);
  assert.match(css, /--gui-ink:/);
  assert.match(css, /--font-heading:\s*var\(--font-heading-family\)/);
  assert.match(css, /--fn-sales:/);
  assert.match(css, /\.dark\s*\{[\s\S]*--primary:\s*var\(--gui-gold\)/);
  assert.match(css, /\.dark\s*\{[\s\S]*--sidebar:\s*var\(--gui-forest\)/);
});

