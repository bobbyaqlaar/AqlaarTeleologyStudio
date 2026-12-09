import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import { dirname, join, relative } from "node:path";
import { fileURLToPath } from "node:url";
import { test } from "node:test";

import {
  endpoint,
  endpointFromEnvOr,
  endpointOr,
  portFromUrl,
  portOf,
} from "./endpoints";

const webRoot = join(dirname(fileURLToPath(import.meta.url)), "..", "..");
const SCANNED = ["app", "lib", "components", "e2e"];

// Built at runtime so this file holds no string the sweep would match: a test
// that exempts itself has never been exercised (`test-that-cannot-fail`).
const HOST = "local" + "host";
const LITERAL = new RegExp(`(?:${HOST}|127\\.0\\.0\\.1):\\d{2,5}`);

// Each exemption names why it survives PB-118, and every one is asserted below
// to STILL carry a literal — an exemption that has quietly become untrue fails
// this test rather than weakening it.
// Exemptions are per LINE, not per file: exempting a whole file would hide the
// next literal added anywhere in it, which is how this sweep first passed a
// mutation that put a hardcoded baseURL back into playwright.config.ts.
const EXEMPT: Record<string, { line: RegExp; why: string }> = {
  "playwright.config.ts": {
    // The whole assignment, not just the name: a looser pattern would let a new
    // literal hide on any line that merely mentions the variable.
    line: /OTS_DATABASE_URL: "postgresql\+psycopg:\/\/[^"]+"/,
    why: "OTS_DATABASE_URL is one string that is both endpoint and credential — PB-119",
  },
};

function scrub(file: string, text: string): string {
  const exempt = EXEMPT[file];
  if (!exempt) return text;
  return text
    .split("\n")
    .filter((line) => !exempt.line.test(line))
    .join("\n");
}

function sourceFiles(dir: string): string[] {
  const out: string[] = [];
  for (const entry of readdirSync(dir, { withFileTypes: true })) {
    const full = join(dir, entry.name);
    if (entry.isDirectory()) {
      if (entry.name === "node_modules") continue;
      out.push(...sourceFiles(full));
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

test("the auth-required e2e API comes from the config file, not from source", () => {
  assert.equal(endpoint("profiles.e2eAuthRequired.api"), "http://localhost:8002");
});

test("the default e2e web origin comes from the config file", () => {
  assert.equal(endpoint("profiles.e2e.web"), "http://localhost:3100");
});

test("an unknown key raises and names the key it could not find", () => {
  assert.throws(
    () => endpoint("profiles.nope.api" as Parameters<typeof endpoint>[0]),
    (error: unknown) => {
      assert.ok(error instanceof Error);
      assert.match(error.message, /profiles\.nope\.api/);
      return true;
    },
  );
});

test("endpointOr takes a value the caller read, and falls back to the file", () => {
  const key = "profiles.e2e.api" as const;
  assert.equal(endpointOr("http://api.example.invalid:9999", key), "http://api.example.invalid:9999");
  assert.equal(endpointOr(undefined, key), endpoint(key));
  assert.equal(endpointOr("", key), endpoint(key));
  assert.equal(endpointOr("   ", key), endpoint(key));
});

test("a non-empty environment variable wins over the file, an empty one does not", () => {
  const name = "OTS_TEST_ENDPOINT_OVERRIDE";
  const key = "profiles.e2e.api" as const;
  const fromFile = endpoint(key);
  try {
    process.env[name] = "http://api.example.invalid:9999";
    assert.equal(endpointFromEnvOr(name, key), "http://api.example.invalid:9999");
    process.env[name] = "";
    assert.equal(endpointFromEnvOr(name, key), fromFile);
    delete process.env[name];
    assert.equal(endpointFromEnvOr(name, key), fromFile);
  } finally {
    delete process.env[name];
  }
});

test("portOf returns a validated number, and refuses a URL that carries no port", () => {
  assert.equal(portOf("profiles.e2eAuthRequired.api"), 8002);
  assert.equal(portOf("profiles.e2e.web"), 3100);
  assert.throws(() => portOf("services.fuseki.dataset"), /port/i);
});

test("the port range is checked, not just parsed", () => {
  assert.equal(portFromUrl("http://example.invalid:8002", "probe"), 8002);
  assert.throws(() => portFromUrl("http://example.invalid:0", "probe"), /1-65535/);
  assert.throws(() => portFromUrl("http://example.invalid", "probe"), /1-65535/);
  assert.throws(() => portFromUrl("not-a-url", "probe"), /not a URL/);
});

test("no source file outside the config file hardcodes a host and port", () => {
  const files = SCANNED.flatMap((dir) => sourceFiles(join(webRoot, dir)));
  files.push(join(webRoot, "playwright.config.ts"));

  // The sweep's own scope, stated with its verdict (`aggregates-name-their-scope`).
  assert.ok(
    files.length > 100,
    `the sweep walked ${files.length} files under ${SCANNED.join(", ")} — too few to have covered apps/web`,
  );

  // It must catch a violation that exists (`gate-integrity`).
  assert.match(`const base = "http://${HOST}:1234";`, LITERAL);

  const offenders = files
    .map((file) => relative(webRoot, file))
    .filter((file) => LITERAL.test(scrub(file, readFileSync(join(webRoot, file), "utf8"))))
    .sort();
  assert.deepEqual(
    offenders,
    [],
    `hardcoded host:port — put it in apps/web/config/endpoints.json and read it through lib/config/endpoints.ts (PB-118). Test fixtures are out of this sweep's scope. Exempt, with reasons: ${JSON.stringify(EXEMPT)}`,
  );
});

test("every exemption still has something to exempt, on the line it names", () => {
  for (const [file, exempt] of Object.entries(EXEMPT)) {
    const exempted = readFileSync(join(webRoot, file), "utf8")
      .split("\n")
      .filter((line) => exempt.line.test(line) && LITERAL.test(line));
    assert.ok(
      exempted.length > 0,
      `${file} no longer hardcodes a host and port on a ${exempt.line} line — delete its EXEMPT entry (${exempt.why})`,
    );
  }
});
