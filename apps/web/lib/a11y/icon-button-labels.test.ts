import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import { dirname, join, relative } from "node:path";
import { fileURLToPath } from "node:url";
import { test } from "node:test";

const root = join(dirname(fileURLToPath(import.meta.url)), "..", "..");
const COMPONENTS = join(root, "components");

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
 * The text of one `<Button …>` opening tag, starting at `from`. Brace- and
 * string-aware: a `>` inside `onClick={() => x > 1}` or inside a string does
 * not end the tag, which a regex over the same text gets wrong.
 */
function openingTag(text: string, from: number): string {
  let i = from;
  let depth = 0;
  let quote: string | null = null;
  while (i < text.length) {
    const c = text[i];
    if (quote !== null) {
      if (c === "\\") {
        i += 2;
        continue;
      }
      if (c === quote) {
        quote = null;
      }
    } else if (c === '"' || c === "'" || c === "`") {
      quote = c;
    } else if (c === "{") {
      depth += 1;
    } else if (c === "}") {
      depth -= 1;
    } else if (c === ">" && depth === 0) {
      return text.slice(from, i + 1);
    }
    i += 1;
  }
  return text.slice(from);
}

interface IconButton {
  where: string;
  tag: string;
}

function iconButtons(): { files: number; found: IconButton[] } {
  const files = tsxFiles(COMPONENTS);
  const found: IconButton[] = [];
  for (const file of files) {
    const text = readFileSync(file, "utf8");
    for (const match of text.matchAll(/<Button\b/g)) {
      const tag = openingTag(text, match.index);
      if (!tag.includes('size="icon"')) {
        continue;
      }
      const line = text.slice(0, match.index).split("\n").length;
      found.push({ where: `${relative(root, file)}:${line}`, tag });
    }
  }
  return { files: files.length, found };
}

/**
 * F17. `process-model-workspace.tsx:918` was a `size="icon"` ghost `Button`
 * whose only content was an `<X />`, removing a method parameter, with no
 * `aria-label`. Its four siblings in that same file carried labels, so the
 * omission was an omission, not a house style.
 *
 * LIMIT, stated rather than implied (`gate-integrity`): this sweep sees only
 * `<Button size="icon"`. An icon-only control written as a bare `<button>`, or
 * as `<Button className="size-8">`, is invisible to it — `components/ui/
 * button.tsx:28` is where `icon` is DEFINED (`size-8`) and contributes no
 * match. The test's name is about the icon-only Buttons it can see.
 *
 * No allowlist: nothing in the tree needs one today, and an entry that can
 * never match is a lie rather than insurance.
 */
test("every icon-only button carries a label", () => {
  const { files, found } = iconButtons();

  // A broken walk or a broken tag scan must read as broken, not as clean
  // (`check-that-fires-on-everything`). The floor is 4 against a real count
  // of 5 — the plan's ">= 10" was written against a tree that does not have
  // ten; see Pass 10.
  assert.ok(files >= 40, `the sweep read only ${files} .tsx files`);
  assert.ok(
    found.length >= 4,
    `the sweep found ${found.length} icon-only Buttons`,
  );

  const unlabelled = found
    .filter((item) => !item.tag.includes("aria-label"))
    .map((item) => item.where);
  assert.deepEqual(
    unlabelled,
    [],
    `icon-only Buttons with no aria-label: ${unlabelled.join(", ")}`,
  );
});

/**
 * The one F17 fixed, named so that losing the label on THAT control fails here
 * even if the sweep above is ever weakened. The count is pinned too: a fifth
 * sibling appearing in the file is a thing to look at, not to absorb silently.
 */
test("the method-parameter remove button says what it removes", () => {
  const file = "components/process-model/process-model-workspace.tsx";
  const text = readFileSync(join(root, file), "utf8");
  assert.ok(text.length > 10000, `${file} read as ${text.length} chars`);

  const tags = [...text.matchAll(/<Button\b/g)]
    .map((match) => openingTag(text, match.index))
    .filter((tag) => tag.includes('size="icon"'));
  assert.equal(tags.length, 5, "process-model icon Buttons");

  const labels = tags
    .map((tag) => /aria-label="([^"]+)"/.exec(tag)?.[1])
    .sort();
  assert.deepEqual(labels, [
    "Move down",
    "Move up",
    "Remove global",
    "Remove parameter",
    "Remove step",
  ]);
});
