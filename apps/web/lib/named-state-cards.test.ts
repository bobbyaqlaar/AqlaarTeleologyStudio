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

test("named-state frame names slot tones and heading font", () => {
  const frame = src("components/engagements/named-state-frame.tsx");
  assert.match(frame, /data-slot="named-state"/);
  assert.match(frame, /data-tone/);
  assert.match(frame, /font-heading/);
  assert.match(frame, /"auth"/);
  assert.match(frame, /"error"/);
  assert.match(frame, /"empty"/);
  assert.match(frame, /"loading"/);
  assert.doesNotMatch(frame, HEX_OR_OKLCH);
});

test("named-state consumers compose NamedStateFrame and keep copy", () => {
  const auth = src("components/engagements/auth-required-state.tsx");
  const failed = src("components/engagements/load-failed-state.tsx");
  const list = src("components/engagements/engagement-list.tsx");
  const loadSwitch = src("components/engagements/workspace-load-switch.tsx");
  const errorPage = src("app/engagements/[id]/error.tsx");

  assert.match(auth, /NamedStateFrame/);
  assert.match(failed, /NamedStateFrame/);
  assert.match(list, /NamedStateFrame/);
  assert.match(loadSwitch, /NamedStateFrame/);
  assert.match(auth, /Sign in to see engagements/);
  assert.match(loadSwitch, /Sign in required/);
  assert.match(failed, /Couldn't load this workspace/);
  assert.match(list, /Couldn't load engagements/);
  assert.match(list, /No engagements yet/);
  assert.match(loadSwitch, /kind === "auth"/);
  assert.match(loadSwitch, /kind === "error"/);
  assert.match(errorPage, /LoadFailedState/);
  assert.match(errorPage, /Could not load engagement/);

  for (const body of [auth, failed, list, loadSwitch, errorPage]) {
    assert.doesNotMatch(body, HEX_OR_OKLCH);
  }
});

