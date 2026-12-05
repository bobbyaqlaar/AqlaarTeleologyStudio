import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { test } from "node:test";

const root = join(dirname(fileURLToPath(import.meta.url)), "..", "..");

/** Every `.tsx` under the app's two screen roots, with its path from apps/web. */
function screenFiles(): { path: string; text: string }[] {
  const found: { path: string; text: string }[] = [];
  const walk = (rel: string): void => {
    for (const entry of readdirSync(join(root, rel), { withFileTypes: true })) {
      const next = `${rel}/${entry.name}`;
      if (entry.isDirectory()) {
        walk(next);
      } else if (entry.name.endsWith(".tsx")) {
        found.push({ path: next, text: readFileSync(join(root, next), "utf8") });
      }
    }
  };
  // `lib/` is deliberately NOT walked: this file lives there and would read
  // itself, and a guard that has to exempt itself is the lever's own example
  // (`test-that-cannot-fail`). lib/alignment/gap-priority.ts:3 does carry the
  // phrase in a code comment; it is a `.ts` and renders on no screen, so it
  // needs no allowlist entry — a dead entry would only look like coverage.
  for (const dir of ["app", "components"]) {
    walk(dir);
  }
  return found;
}

// Describes where a drafted initiative CAME FROM — the data source the
// heuristic read (`:137`, `:144`, `:213`, `:261`) — not a verdict rendered
// about a unit. An exact path, so a new offender in a new file still fails.
// initiative-card.tsx:39 is the same provenance family but reads "From
// alignment scores", which matches neither literal below; it is left out
// rather than carried as a dead entry, the way gap-priority.ts is.
const PROVENANCE_ALLOWED = new Set([
  "components/initiatives/initiatives-workspace.tsx",
]);

test("no screen calls the coverage total an alignment score", () => {
  const files = screenFiles();
  // First, so a broken walk cannot pass the loop vacuously
  // (`test-that-cannot-fail`). 117 `.tsx` under app/ + components/ today.
  assert.ok(
    files.length >= 100,
    `walked ${files.length} .tsx files, expected at least 100`,
  );
  // Built at runtime so this file does not contain the literals it bans, and
  // stays correct if the walk roots are ever widened.
  const banned = ["Alignment" + " score", "alignment" + " scores first"];
  const offenders: string[] = [];
  for (const file of files) {
    if (PROVENANCE_ALLOWED.has(file.path)) {
      continue;
    }
    for (const needle of banned) {
      if (file.text.includes(needle)) {
        offenders.push(`${file.path}: ${needle}`);
      }
    }
  }
  assert.deepEqual(
    offenders,
    [],
    `the total is capture completeness, not an alignment verdict (PB-109 owns the verdict): ${offenders.join(", ")}`,
  );
});
