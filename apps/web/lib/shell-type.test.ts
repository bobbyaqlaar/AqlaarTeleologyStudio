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
const HARDCODED_TW_HUES =
  /\b(?:bg|text|border)-(?:amber|emerald|blue|red|green|yellow|slate|zinc|gray|indigo|purple|violet|pink|orange|teal|cyan)-\d{2,3}\b/;

test("AppHeader uses wordmark, font-heading, non-duplicating crumbs, Functions popover, and Settings link", () => {
  const header = src("components/shell/app-header.tsx");
  assert.match(header, /data-slot="wordmark"/);
  assert.match(header, /<h1 className="[^"]*font-heading/);
  assert.match(header, /lastCrumb\.label === title/);
  assert.match(header, /visibleCrumbs/);
  assert.match(header, /FunctionDirectoryPopover/);
  assert.match(header, /data-slot="settings-governance-link"/);
  assert.match(header, /RoleSwitcher/);
  assert.doesNotMatch(header, HEX_OR_OKLCH);
});

test("all Step 1, shell, settings, and StatusBanner components stay 100% CSS-token configurable", () => {
  const css = src("app/globals.css");
  assert.match(css, /--gui-font-sans:/);
  assert.match(css, /--gui-font-mono:/);
  assert.match(css, /--status-info-surface:/);
  assert.match(css, /--status-error-surface:/);
  assert.match(css, /--wizard-pinned-surface:/);
  assert.match(css, /--wizard-copied-surface:/);

  for (const rel of [
    "components/shell/app-header.tsx",
    "components/shell/app-shell.tsx",
    "components/shell/engagement-stepper.tsx",
    "components/shell/wizard-footer.tsx",
    "components/shell/function-directory-popover.tsx",
    "components/shared/status-banner.tsx",
    "components/scope/vertical-process-matrix.tsx",
    "components/scope/enterprise-functions-directory.tsx",
    "components/scope/scope-directory-workspace.tsx",
    "components/settings/settings-governance-workspace.tsx",
    "components/engagements/engagement-config-panel.tsx",
    "components/process/process-unified-workspace.tsx",
    "components/process/process-workspace.tsx",
    "components/process/participating-functions-bar.tsx",
    "components/process/bpmn-edit-proposals-panel.tsx",
    "components/process/system-coverage-matrix.tsx",
    "components/process-model/process-model-workspace.tsx",
    "components/bpmn/function-tag-panel.tsx",
    "components/inventory/application-picker.tsx",
    "components/inventory/application-tag-panel.tsx",
    "components/inventory/inventory-dialog.tsx",
    "components/inventory/inventory-workspace.tsx",
    "components/inventory/primary-application.tsx",
    "components/shared/remove-dialog.tsx",
    "components/bpmn/bpmn-task-list.tsx",
    "components/ai/gap-suggestions-drawer.tsx",
    "components/streams/stream-tabs.tsx",
    "components/ontology/ontology-workspace.tsx",
    "components/ontology/owl-class-panel.tsx",
    "components/ontology/shacl-violations-panel.tsx",
    "components/ontology/technical-details.tsx",
    "components/ontology/thesaurus-panel.tsx",
    "components/ontology/ai-link-suggestions-panel.tsx",
    "components/teleology/teleology-workspace.tsx",
    "components/teleology/teleology-row-editor.tsx",
    "components/teleology/teleology-matrix-table.tsx",
    "components/teleology/objectives-editor.tsx",
    "components/teleology/org-theme-section.tsx",
    "components/teleology/client-purpose-section.tsx",
    "components/teleology/client-purpose-dialog.tsx",
    "components/shared/business-values.tsx",
    "components/streams/stream-chip-bar.tsx",
    "lib/constants/org-themes.ts",
    "components/alignment/alignment-workspace.tsx",
    "components/initiatives/initiatives-workspace.tsx",
    "components/initiatives/initiative-card.tsx",
    "components/initiatives/initiative-form.tsx",
    "components/initiatives/initiative-linkage.tsx",
    "components/alignment/alignment-heatmap.tsx",
    "components/alignment/alignment-detail-panel.tsx",
    "components/alignment/score-badge.tsx",
    "components/alignment/solution-option-card.tsx",
    "components/reality/reality-workspace.tsx",
  ]) {
    const file = src(rel);
    assert.doesNotMatch(file, HEX_OR_OKLCH, `${rel} must not hardcode hex/oklch`);
    assert.doesNotMatch(
      file,
      HARDCODED_TW_HUES,
      `${rel} must use semantic CSS tokens instead of hardcoded Tailwind hues`,
    );
  }
});
