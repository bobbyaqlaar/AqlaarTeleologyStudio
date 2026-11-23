import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { test } from "node:test";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");

function src(rel: string): string {
  return readFileSync(join(root, rel), "utf8");
}

const HEX_OR_OKLCH = /#[0-9a-fA-F]{3,8}|oklch\(/;

test("RoleSwitcher SSO is name and sign out; no Dev label; setRole kept; required hides radio", () => {
  const body = src("components/shell/role-switcher.tsx");
  assert.doesNotMatch(body, /Dev role switcher/);
  assert.match(body, /setRole/);
  assert.match(body, /Sign out/);
  assert.match(body, /NEXT_PUBLIC_OTS_AUTH_MODE/);
  assert.match(body, /!== "required"/);
  assert.doesNotMatch(body, HEX_OR_OKLCH);
  assert.doesNotMatch(body, /text-emerald-500/);
});

test("dev Simulate preview error checkbox and hardcoded demo names removed from runtime UI", () => {
  const connectors = src("components/connectors/connectors-workspace.tsx");
  assert.doesNotMatch(connectors, /Simulate preview error/);
  assert.doesNotMatch(connectors, /simulateError/);

  for (const rel of [
    "lib/auth/session.ts",
    "lib/context/role-context.tsx",
    "components/comments/comment-thread.tsx",
    "components/workshop/workshop-workspace.tsx",
  ]) {
    const file = src(rel);
    assert.doesNotMatch(file, /Alex Morgan/, `${rel} should not hardcode Alex Morgan`);
    assert.doesNotMatch(file, /Jordan Lee/, `${rel} should not hardcode Jordan Lee`);
  }
});

test("inline FunctionUnitLegend cards replaced by single header popover", () => {
  assert.equal(
    existsSync(join(root, "components/functions/function-unit-legend.tsx")),
    false,
  );
  const header = src("components/shell/app-header.tsx");
  assert.match(header, /FunctionDirectoryPopover/);

  for (const rel of [
    "app/engagements/page.tsx",
    "app/engagements/[id]/page.tsx",
    "app/engagements/[id]/streams/page.tsx",
    "components/process/process-workspace.tsx",
    "components/ontology/ontology-workspace.tsx",
    "components/teleology/teleology-workspace.tsx",
  ]) {
    assert.doesNotMatch(
      src(rel),
      /FunctionUnitLegend/,
      `${rel} should not render inline FunctionUnitLegend`,
    );
  }
});

test("list page has no Consultant workspace README banner", () => {
  const page = src("app/engagements/page.tsx");
  assert.doesNotMatch(page, /Consultant workspace/);
  assert.match(page, /EngagementList/);
});
