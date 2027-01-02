import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { AlignmentHeatmap } from "@/components/alignment/alignment-heatmap";
import {
  OrgThemeSection,
  OrgThemeSummary,
} from "@/components/teleology/org-theme-section";
import { ORG_THEMES, ORG_THEME_MAP } from "@/lib/constants/org-themes";
import type { AlignmentStream, OrgAmbitions, OrgTheme } from "@/lib/types";

// PB-109. Typed by hand, so a value that is missing, renamed or added in one
// place only is noticed; `Record` makes the compiler ask for each of them.
const LABELS: Record<OrgTheme, string> = {
  revenue: "Revenue",
  cost: "Cost",
  cx: "Customer experience",
  ttm: "Time to market",
  ix: "Internal - Experience",
  risk: "Enterprise risk management",
  brand: "Brand enhancement",
};
const INTERNAL = ["ix", "risk", "brand"];
const IDS = Object.keys(LABELS) as OrgTheme[];

const ambitions = (said: Partial<OrgAmbitions>): OrgAmbitions => ({
  ...(Object.fromEntries(IDS.map((id) => [id, []])) as unknown as OrgAmbitions),
  ...said,
});

function src(rel: string): string {
  return readFileSync(new URL(`../../${rel}`, import.meta.url), "utf8");
}

/** The words a reader sees, tags left out. */
const words = (html: string): string =>
  html
    .replace(/<[^>]+>/g, "|")
    .replace(/\|+/g, "|")
    .replaceAll("&#x27;", "'");

test("the seven business values are the owner's, in one order", () => {
  assert.deepEqual(
    ORG_THEMES.map(({ id, label }) => [id, label]),
    Object.entries(LABELS),
  );
  assert.deepEqual(
    ORG_THEMES.filter((value) => value.internal).map(({ id }) => id),
    INTERNAL,
  );
});

test("the list is the API's list, word for word", () => {
  const source = src("../../services/api/org_themes.py");
  const list = source.split("BUSINESS_VALUES")[1].split("\n)\n")[0];
  const inPython = [...list.matchAll(/BusinessValue\(([\s\S]*?)\n {4}\)/g)].map(
    ([, body]) => {
      const text = (field: string): string | undefined =>
        body.match(new RegExp(`\\b${field}="([^"]*)"`))?.[1];
      return {
        id: text("id"),
        label: text("label"),
        description: text("description"),
        internal: body.includes("internal=True"),
      };
    },
  );
  assert.deepEqual(
    inPython,
    ORG_THEMES.map(({ id, label, description, internal }) => ({
      id,
      label,
      description,
      internal,
    })),
  );
});

test("each value has colours of its own, and they exist", () => {
  const css = src("app/globals.css");
  const accents = IDS.map((id) => {
    const { surfaceClass, badgeClass } = ORG_THEME_MAP[id];
    assert.equal(surfaceClass, `bg-org-${id}-surface`);
    assert.equal(
      badgeClass,
      `bg-org-${id}-surface text-foreground border-org-${id}`,
    );
    for (const name of [surfaceClass, `border-org-${id}`]) {
      assert.match(css, new RegExp(`\\.${name} \\{`), name);
    }
    const defined = [...css.matchAll(new RegExp(`--org-${id}: (.+);`, "g"))];
    assert.equal(defined.length, 2, `${id} in light and in dark`);
    return defined[0][1];
  });
  assert.equal(new Set(accents).size, 7);
});

test("the three internal values stand under the word Internal", () => {
  const html = renderToStaticMarkup(
    createElement(OrgThemeSection, {
      orgAmbitions: ambitions({}),
      onChange: () => undefined,
    }),
  );
  const [client, internal] = words(html).split("|Internal|");
  for (const id of IDS) {
    const inside = INTERNAL.includes(id);
    assert.equal(internal.includes(LABELS[id]), inside, id);
    assert.equal(client.includes(LABELS[id]), !inside, id);
  }
});

test("the goal editor offers each value with what it means", () => {
  const html = renderToStaticMarkup(
    createElement(OrgThemeSection, {
      orgAmbitions: ambitions({ risk: ["Quantum-safe systems"] }),
      onChange: () => undefined,
    }),
  );
  assert.match(words(html), /^\|Business values\|/);
  for (const { id, label, description } of ORG_THEMES) {
    assert.ok(words(html).includes(`|${label}|${description}|`), id);
  }
  assert.ok(html.includes("Quantum-safe systems"));
});

test("the matrix shows only the values in use, by name", () => {
  const shown = (said: Partial<OrgAmbitions>): string =>
    words(
      renderToStaticMarkup(
        createElement(OrgThemeSummary, { orgAmbitions: ambitions(said) }),
      ),
    );
  assert.equal(
    shown({ ix: ["a", "b"], risk: ["c"] }),
    "|Internal - Experience · 2|Risk · 1|",
  );
  assert.equal(shown({}), "|None named|");
});

test("Gap Analysis has a column for each value, three under Internal", () => {
  const stream: AlignmentStream = {
    streamType: "o2c",
    approvalStatus: "draft",
    units: [
      {
        functionUnit: null,
        teleologyRowId: null,
        approvalStatus: "draft",
        goals: [],
        gaps: [],
        ambitions: [],
        // One more in each column than in the one before it.
        orgAmbitions: Object.fromEntries(
          IDS.map((id, index) => [id, Array(index + 1).fill("x")]),
        ) as unknown as OrgAmbitions,
        evidence: {
          stepCount: 0,
          stepsWithSystems: 0,
          systems: [],
          stepNames: [],
          ontologyClasses: 0,
          bpmnLinkedClasses: 0,
          goalLinkedClasses: 0,
          commentCount: 0,
          openComments: 0,
        },
        score: 10,
        scoreBreakdown: {
          goalsDefined: 0,
          processEvidence: 0,
          systemCoverage: 0,
          ontologyCoverage: 0,
          goalTraceability: 0,
          feedbackClear: 0,
        },
      },
    ],
  };
  const html = renderToStaticMarkup(
    createElement(AlignmentHeatmap, {
      stream,
      selectedUnit: null,
      onSelect: () => undefined,
    }),
  );
  const [first, second] = html.split("</tr>");
  assert.match(
    words(first),
    /\|Target\|Reality\|Rev\|Cost\|CX\|TTM\|Internal\|Status\|/,
  );
  assert.match(first, /<th[^>]*colSpan="3"[^>]*>Internal</);
  assert.equal(words(second), "|Experience|Risk|Brand|");
  // Every row has as many cells as the two header rows describe.
  const body = html.split("<tbody>")[1];
  assert.equal((body.match(/<td/g) ?? []).length, 4 + 7 + 2);
  assert.match(words(body), /\|1\|2\|3\|4\|5\|6\|7\|/);
});
