import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";

import {
  AppBreadcrumbs,
  type BreadcrumbItem,
} from "@/components/shell/app-breadcrumbs";
import { AppHeader } from "@/components/shell/app-header";
import { RoleProvider } from "@/lib/context/role-context";
import { WORKFLOW_STEPS, normalizeWizardStep } from "@/lib/constants/navigation";
import type { WorkflowStep } from "@/lib/types";

// PB-170, PB-173 and PB-174. What a browser measures is in
// e2e/readable-screens.spec.ts; CI does not run that one, so the parts that can
// be read without a browser are held here.

const webRoot = join(dirname(fileURLToPath(import.meta.url)), "..");

function src(rel: string): string {
  return readFileSync(join(webRoot, rel), "utf8");
}

interface Crumb {
  label: string;
  href: string | null;
  current: boolean;
}

function readTrail(html: string): Crumb[] {
  const nav = /<nav aria-label="Breadcrumb"[^>]*>([\s\S]*?)<\/nav>/.exec(html);
  if (!nav) return [];
  return [...nav[1].matchAll(/<(a|span)\b([^>]*)>([^<]*)<\/\1>/g)].map(
    ([, , attributes, label]) => ({
      label,
      href: /href="([^"]*)"/.exec(attributes)?.[1] ?? null,
      current: attributes.includes('aria-current="page"'),
    }),
  );
}

const TRAIL: BreadcrumbItem[] = [
  { label: "Engagements", href: "/engagements" },
  { label: "Globex", href: "/engagements/e1" },
  { label: "Settings", href: "/engagements/e1/settings" },
  { label: "People" },
];

function renderHeader(breadcrumbs: BreadcrumbItem[], title: string): string {
  const header = createElement(AppHeader, { breadcrumbs, title });
  return renderToStaticMarkup(createElement(RoleProvider, null, header));
}

for (const length of [1, 2, 4]) {
  const items = [...TRAIL.slice(0, length - 1), { label: "Here" }];
  const parents = items
    .slice(0, -1)
    .map(({ label, href }) => ({ label, href, current: false }));

  test(`a path of ${length} marks the page on screen, and links the others`, () => {
    const html = renderToStaticMarkup(createElement(AppBreadcrumbs, { items }));
    assert.deepEqual(readTrail(html), [
      ...parents,
      { label: "Here", href: null, current: true },
    ]);
  });

  test(`a path of ${length} under a title that repeats it marks no parent`, () => {
    const html = renderHeader(items, "Here");
    assert.match(html, /<h1[^>]*>Here<\/h1>/);
    assert.deepEqual(readTrail(html), parents);
  });

  test(`a path of ${length} under another title still marks the page`, () => {
    const html = renderHeader(items, "Another title");
    assert.deepEqual(readTrail(html), [
      ...parents,
      { label: "Here", href: null, current: true },
    ]);
  });
}

test("a step's path names another step only when the address is inside it", () => {
  const base = "app/engagements/[id]";
  const pages = readdirSync(join(webRoot, base), {
    recursive: true,
    encoding: "utf8",
  }).filter((file) => file.endsWith("page.tsx"));

  const checked = new Set<string>();
  for (const page of pages) {
    const text = src(`${base}/${page}`);
    const named = /currentStep="([^"]+)"/.exec(text)?.[1];
    if (!named) continue;
    const step = normalizeWizardStep(named as WorkflowStep);
    const trail = /breadcrumbs=\{\[([\s\S]*?)\n {6}\]\}/.exec(text)?.[1];
    assert.ok(trail, `${page} has no path to read`);
    const others = WORKFLOW_STEPS.filter((meta) => meta.step !== step).flatMap(
      ({ label, shortLabel }) => [label, shortLabel],
    );
    const crumbs = [
      ...trail.matchAll(/label: "([^"]+)"(?:,\s*href: `[^`]*?\}([^`]*)`)?/g),
    ];
    for (const [, label, suffix] of crumbs) {
      if (!others.includes(label)) continue;
      assert.ok(
        suffix && `/${page}`.startsWith(`${suffix}/`),
        `${page} lists "${label}" as a parent`,
      );
    }
    checked.add(step);
  }
  assert.deepEqual(checked, new Set(WORKFLOW_STEPS.map(({ step }) => step)));
});

test("the first column cannot shrink away from the column pinned beside it", () => {
  const matrix = src("components/scope/vertical-process-matrix.tsx");
  const first = [...matrix.matchAll(/"sticky left-0 [^"]*"/g)].map(String);
  const beside = [...matrix.matchAll(/"sticky left-64 [^"]*"/g)];
  assert.equal(first.length, 2);
  assert.equal(beside.length, 2);
  for (const classes of first) {
    assert.match(classes, / w-64 /);
    assert.match(classes, / min-w-64 /);
  }
});

test("a diagram has one canvas colour, which dark mode does not change", () => {
  const css = src("app/globals.css");
  const root = /^:root \{([\s\S]*?)^\}/m.exec(css)?.[1] ?? "";
  const dark = /^\.dark \{([\s\S]*?)^\}/m.exec(css)?.[1] ?? "";
  assert.match(root, /--diagram-canvas: oklch\(/);
  assert.match(dark, /--card:/);
  assert.doesNotMatch(dark, /--diagram-canvas/);
  assert.match(css, /--color-diagram-canvas: var\(--diagram-canvas\)/);
  assert.match(
    src("components/bpmn/bpmn-editor.tsx"),
    /className="[^"]*\bbg-diagram-canvas\b/,
  );
});
