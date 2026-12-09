import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import { dirname, join, relative } from "node:path";
import { fileURLToPath } from "node:url";
import { test } from "node:test";

import { requiredSecret } from "./credentials";

const webRoot = join(dirname(fileURLToPath(import.meta.url)), "..", "..");

// Built at runtime so this file holds no string its own sweeps would match.
const URL_WITH_CREDENTIALS = new RegExp("://[A-Za-z0-9_.\\-]+:[A-Za-z0-9_.\\-]+@");
const LITERAL_PASSWORD = new RegExp("pass" + "word:\\s*\"[^\"]+\"");

/** Files a run reads. Test files hold fixtures — a URL in an assertion is the
 * expected value, not configuration — so they are out, as on the Python side. */
function tsFiles(dir: string): string[] {
  const out: string[] = [];
  for (const entry of readdirSync(dir, { withFileTypes: true })) {
    const full = join(dir, entry.name);
    if (entry.isDirectory()) {
      if (entry.name === "node_modules") continue;
      out.push(...tsFiles(full));
    } else if (
      (entry.name.endsWith(".ts") || entry.name.endsWith(".tsx")) &&
      !entry.name.endsWith(".test.ts") &&
      !entry.name.endsWith(".test.tsx")
    ) {
      out.push(full);
    }
  }
  return out;
}

test("requiredSecret refuses an unset, empty or blank value", () => {
  const name = "OTS_TEST_WEB_SECRET";
  delete process.env[name];
  assert.throws(() => requiredSecret(name), new RegExp(name));
  process.env[name] = "";
  assert.throws(() => requiredSecret(name), new RegExp(name));
  process.env[name] = "   ";
  assert.throws(() => requiredSecret(name), new RegExp(name));
  process.env[name] = "a-value";
  assert.equal(requiredSecret(name), "a-value");
  delete process.env[name];
});

test("requiredSecret names the template rather than suggesting a value", () => {
  const name = "OTS_TEST_WEB_SECRET";
  delete process.env[name];
  assert.throws(() => requiredSecret(name), /\.env\.example/);
});

test("no e2e spec carries a literal password", () => {
  const files = tsFiles(join(webRoot, "e2e"));
  assert.ok(files.length > 5, `the sweep walked ${files.length} files under e2e — too few`);
  assert.match(`  pass` + `word: "a-value",`, LITERAL_PASSWORD);

  const offenders = files
    .filter((file) => LITERAL_PASSWORD.test(readFileSync(file, "utf8")))
    .map((file) => relative(webRoot, file))
    .sort();
  assert.deepEqual(
    offenders,
    [],
    "a literal password in an e2e spec — read it with requiredSecret (PB-119)",
  );
});

test("no file under apps/web embeds credentials in a URL", () => {
  const files = [
    ...tsFiles(join(webRoot, "e2e")),
    ...tsFiles(join(webRoot, "lib")),
    ...tsFiles(join(webRoot, "app")),
    join(webRoot, "playwright.config.ts"),
  ];
  assert.ok(files.length > 100, `the sweep walked ${files.length} files — too few`);
  assert.match("postgresql://u:p@h/db", URL_WITH_CREDENTIALS);

  const offenders = files
    .filter((file) => URL_WITH_CREDENTIALS.test(readFileSync(file, "utf8")))
    .map((file) => relative(webRoot, file))
    .sort();
  assert.deepEqual(
    offenders,
    [],
    "credentials embedded in a URL under apps/web — the API loads .env itself (PB-119)",
  );
});
