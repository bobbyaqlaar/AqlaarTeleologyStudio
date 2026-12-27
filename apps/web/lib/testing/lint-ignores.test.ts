import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

import { ESLint } from "eslint";

/** apps/web, from this file's own location. */
const WEB = join(dirname(fileURLToPath(import.meta.url)), "..", "..");

/**
 * Every Next dist dir the app is configured to build into: the `distDir`
 * default in next.config.ts, and every OTS_NEXT_DIST_DIR a webServer sets in
 * any Playwright config. Parsed from those files, so a new one cannot be missed.
 */
function configuredDistDirs(): string[] {
  const next = readFileSync(join(WEB, "next.config.ts"), "utf8");
  const playwright = readdirSync(WEB)
    .filter((name) => /^playwright.*\.config\.ts$/.test(name))
    .map((name) => readFileSync(join(WEB, name), "utf8"))
    .join("\n");
  const dirs = [
    ...next.matchAll(/OTS_NEXT_DIST_DIR\s*\?\?\s*"([^"]+)"/g),
    ...playwright.matchAll(/OTS_NEXT_DIST_DIR:\s*"([^"]+)"/g),
  ].map((m) => m[1]);
  return [...new Set(dirs)];
}

const eslint = new ESLint({ cwd: WEB });

test("the dist-dir parse finds the directories it exists to check", () => {
  // PB-120. If the parse finds nothing, every directory "is ignored".
  const dirs = configuredDistDirs();
  assert.ok(dirs.includes(".next"), `next.config.ts default not found in ${JSON.stringify(dirs)}`);
  assert.ok(
    dirs.includes(".next-sso-required"),
    `playwright.config.ts's sso-required dist dir not found in ${JSON.stringify(dirs)}`,
  );
  assert.ok(
    dirs.includes(".next-production"),
    `playwright.production.config.ts's dist dir not found in ${JSON.stringify(dirs)}`,
  );
});

test("lint ignores every Next dist dir the app builds into", async () => {
  // PB-120. A dist dir lint does not ignore puts compiled chunks into
  // `npm run lint`: 691 errors instead of 14, measured 2026-12-20, and the
  // ratchet in apps/web/ci-baseline.json was once set on such a reading.
  for (const dir of configuredDistDirs()) {
    const probe = join(WEB, dir, "static", "chunks", "probe.js");
    assert.equal(await eslint.isPathIgnored(probe), true, `eslint lints ${dir}/`);
  }
});

test("lint still reads source, so the probe above can fail", async () => {
  const source = join(WEB, "lib", "testing", "budgets.ts");
  assert.equal(await eslint.isPathIgnored(source), false, "eslint ignores lib/testing/budgets.ts");
});
