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

test("the browser suite's API servers write only to its own stores, which it deletes", () => {
  assert.notEqual(endpoint("profiles.e2e.dataset"), endpoint("services.fuseki.dataset"));
  assert.notEqual(endpoint("profiles.e2e.database"), endpoint("services.postgres.database"));
  const config = readFileSync(join(webRoot, "playwright.config.ts"), "utf8");
  const shared = config.slice(config.indexOf("const OWN_STORES = {"), config.indexOf("} as const;"));
  assert.match(shared, /FUSEKI_DATASET: endpoint\("profiles\.e2e\.dataset"\)/);
  assert.match(shared, /OTS_DB_NAME: endpoint\("profiles\.e2e\.database"\)/);
  // Blank, so a DSN in the shell or in .env cannot win over OTS_DB_NAME.
  assert.match(shared, /OTS_DATABASE_URL: ""/);
  const servers = config.split("uvicorn main:app").slice(1);
  assert.equal(servers.length, 2);
  for (const server of servers) {
    assert.match(server.slice(0, server.indexOf("url:")), /^\s+\.\.\.OWN_STORES,$/m);
    // An API that was already running writes to the developer's database.
    const rest = server.slice(server.indexOf("url:"));
    assert.match(rest, /^url: .*\n\s+(\/\/.*\n\s+)*reuseExistingServer: false,/);
  }
  // The first API makes it; the second must not empty it again.
  assert.equal(config.split("own_database.py recreate").length, 2);
  assert.ok(config.indexOf("own_database.py recreate") < config.indexOf("uvicorn main:app"));
  assert.match(config, /globalTeardown: "\.\/e2e\/lib\/drop-e2e-data\.ts"/);
  const teardown = readFileSync(join(webRoot, "e2e/lib/drop-e2e-data.ts"), "utf8");
  assert.match(teardown, /own_database\.py", "drop"/);
});

// Built at runtime so this file holds no string the sweep would match: a test
// that exempts itself has never been exercised (`test-that-cannot-fail`).
const HOST = "local" + "host";
const LITERAL = new RegExp(`(?:${HOST}|127\\.0\\.0\\.1):\\d{2,5}`);

// Each exemption names why it survives PB-118, and every one is asserted below
// to STILL carry a literal — an exemption that has quietly become untrue fails
// this test rather than weakening it.
// This sweep had one exemption, for the credential-bearing OTS_DATABASE_URL
// lines in playwright.config.ts. PB-119 deleted those lines, so the exemption
// and its anti-rot test are gone too: an exemption list with nothing in it is a
// loop over an empty collection wearing the shape of a guard
// (`test-that-cannot-fail`). The sweep now demands zero literals, full stop.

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
    .filter((file) => LITERAL.test(readFileSync(join(webRoot, file), "utf8")))
    .sort();
  assert.deepEqual(
    offenders,
    [],
    `hardcoded host:port — put it in apps/web/config/endpoints.json and read it through lib/config/endpoints.ts (PB-118). Test fixtures are out of this sweep's scope, and there are no exemptions`,
  );
});

