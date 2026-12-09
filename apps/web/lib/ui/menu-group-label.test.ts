import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import { dirname, join, relative } from "node:path";
import { fileURLToPath } from "node:url";
import { test } from "node:test";

const webRoot = join(dirname(fileURLToPath(import.meta.url)), "..", "..");
const COMPONENTS = join(webRoot, "components");

// Base UI's MenuGroupLabel throws "MenuGroupContext is missing" unless it sits
// inside Menu.Group or Menu.RadioGroup. It says so at runtime, when a user
// opens the menu — and the error boundary then replaces the whole screen, which
// is how PB-122 reached production-shaped code unnoticed. This says it at
// `npm test` instead. Built at runtime so this file is not its own match.
const LABEL = "DropdownMenu" + "Label";
const GROUPS = ["DropdownMenu" + "Group", "DropdownMenu" + "RadioGroup"];

function tsxFiles(dir: string): string[] {
  const out: string[] = [];
  for (const entry of readdirSync(dir, { withFileTypes: true })) {
    const full = join(dir, entry.name);
    if (entry.isDirectory()) {
      out.push(...tsxFiles(full));
    } else if (entry.name.endsWith(".tsx")) {
      out.push(full);
    }
  }
  return out;
}

/**
 * Labels in `source` that no group encloses, by line number. A line-based walk
 * rather than a parse: it tracks how many group elements are open, which is
 * what Base UI's context actually follows.
 */
export function ungroupedLabels(source: string): number[] {
  const offenders: number[] = [];
  let depth = 0;
  source.split("\n").forEach((line, index) => {
    for (const group of GROUPS) {
      if (line.includes(`</${group}>`)) depth -= 1;
      // An opening tag that is not also self-closing on the same line.
      if (line.includes(`<${group}`) && !line.includes(`</${group}>`)) depth += 1;
    }
    if (line.includes(`<${LABEL}`) && depth <= 0) offenders.push(index + 1);
  });
  return offenders;
}

test("the walk counts a group as open only while it is open", () => {
  const inside = [`<${GROUPS[0]}>`, `  <${LABEL}>Role</${LABEL}>`, `</${GROUPS[0]}>`].join("\n");
  const after = [`<${GROUPS[0]}>`, `</${GROUPS[0]}>`, `<${LABEL}>Role</${LABEL}>`].join("\n");
  const never = [`<DropdownMenuContent>`, `  <${LABEL}>Role</${LABEL}>`].join("\n");
  assert.deepEqual(ungroupedLabels(inside), [], "a label inside a group is fine");
  assert.deepEqual(ungroupedLabels(after), [3], "a label after the group closes is not");
  assert.deepEqual(ungroupedLabels(never), [2], "a label with no group at all is not");
  assert.deepEqual(
    ungroupedLabels([`<${GROUPS[1]}>`, `  <${LABEL}>Role</${LABEL}>`, `</${GROUPS[1]}>`].join("\n")),
    [],
    "a radio group satisfies Base UI too",
  );
});

test("no menu label is rendered outside its group", () => {
  const files = tsxFiles(COMPONENTS).filter(
    (file) => !file.endsWith(join("ui", "dropdown-menu.tsx")),
  );
  // 94 .tsx files under components/ at the time of writing; the floor is a
  // sanity bound on the walk itself, not a count to keep in step.
  assert.ok(
    files.length > 50,
    `the sweep walked ${files.length} files under components — too few to have covered it`,
  );

  const offenders = files
    .flatMap((file) =>
      ungroupedLabels(readFileSync(file, "utf8")).map(
        (line) => `${relative(webRoot, file)}:${line}`,
      ),
    )
    .sort();
  assert.deepEqual(
    offenders,
    [],
    `${LABEL} outside a group — Base UI throws "MenuGroupContext is missing" when the menu opens and the error boundary takes the whole screen (PB-122). Wrap it in ${GROUPS[0]}.`,
  );
});

test("the tree still holds the correct usage this sweep is proved against", () => {
  const roleSwitcher = readFileSync(join(COMPONENTS, "shell", "role-switcher.tsx"), "utf8");
  assert.ok(roleSwitcher.includes(`<${LABEL}`), "role-switcher.tsx should still render a menu label");
  assert.deepEqual(
    ungroupedLabels(roleSwitcher),
    [],
    "role-switcher.tsx is this sweep's positive control: its label is inside a radio group",
  );
});
