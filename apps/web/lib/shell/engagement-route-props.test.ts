import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import { dirname, join, relative } from "node:path";
import { fileURLToPath } from "node:url";
import { test } from "node:test";

const root = join(dirname(fileURLToPath(import.meta.url)), "..", "..");
const ENGAGEMENT_ROUTES = join(root, "app", "engagements", "[id]");

/**
 * Routes that render `<AppShell>` with NO engagement in scope, and so have
 * nothing to pass. Exact paths, never a pattern: a pattern would quietly
 * exempt the next route someone adds under the same folder
 * (`test-that-cannot-fail`). Empty today — every `<AppShell>` under
 * `[id]` has the engagement loaded, because `[id]` is the engagement.
 */
const NO_ENGAGEMENT_IN_SCOPE: string[] = [];

function routePages(): { path: string; text: string }[] {
  const found: { path: string; text: string }[] = [];
  const walk = (dir: string): void => {
    for (const entry of readdirSync(dir, { withFileTypes: true })) {
      const next = join(dir, entry.name);
      if (entry.isDirectory()) {
        walk(next);
      } else if (entry.name === "page.tsx") {
        found.push({
          path: relative(root, next),
          text: readFileSync(next, "utf8"),
        });
      }
    }
  };
  walk(ENGAGEMENT_ROUTES);
  return found;
}

test("every engagement route passes the function directory to AppShell", () => {
  const pages = routePages();

  // `grep-for-siblings` as a test, which is the point of this file: F10 was one
  // route missed by a fix applied route by route. Both counts are asserted
  // BEFORE the per-file check, so a walk that found nothing — a moved folder, a
  // renamed file — cannot report a clean sweep.
  assert.ok(
    pages.length >= 7,
    `walked ${pages.length} page.tsx under app/engagements/[id]`,
  );
  const shellPages = pages.filter((page) => page.text.includes("<AppShell"));
  assert.ok(
    shellPages.length >= 7,
    `only ${shellPages.length} of ${pages.length} routes render <AppShell>`,
  );

  // The header renders FunctionDirectoryPopover with whatever it received, and
  // resolveEnterpriseFunctions(undefined, undefined) falls back to the FULL
  // standard library — so a route that passes nothing does not show an empty
  // directory, it shows someone else's directory as this client's count
  // (`ambiguous-signals`, `aggregates-name-their-scope`).
  const missing = shellPages
    .filter((page) => !NO_ENGAGEMENT_IN_SCOPE.includes(page.path))
    .filter(
      (page) =>
        !page.text.includes("enterpriseFunctions=") ||
        !page.text.includes("functionUnits="),
    )
    .map((page) => page.path);

  assert.deepEqual(
    missing,
    [],
    "these routes render <AppShell> without the engagement's function directory, " +
      "so the header shows the standard library's size as the client's count",
  );
});
