import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";

import { GapSuggestionsDrawer } from "@/components/ai/gap-suggestions-drawer";
import {
  GAP_MODEL_UNAVAILABLE_BADGE,
  GAP_MODEL_UNAVAILABLE_NOTE,
  MODEL_PROVIDERS,
  describeInitiativeDraft,
  modelWasUnavailable,
} from "@/lib/ai/model-source";
import { aiGapService } from "@/lib/services/process-service";
import type { AiGapSuggestion, Initiative } from "@/lib/types";

// PB-133. The API's `source` on gaps/analyze and draft-initiatives (PB-131):
// plain "heuristic" = the model produced nothing usable; anything else names
// the model that answered. The screen must say which.

const webRoot = join(dirname(fileURLToPath(import.meta.url)), "..", "..");

function src(rel: string): string {
  return readFileSync(join(webRoot, rel), "utf8");
}

test("only plain 'heuristic' reads as the model being unavailable", () => {
  assert.equal(modelWasUnavailable("heuristic"), true);
  // Every value the two routes emit when a model answered.
  for (const answered of [
    "heuristic+llm",
    "heuristic+llm(claude)",
    "heuristic+ollama",
    "heuristic+stub",
    "heuristic+openrouter",
    "heuristic+claude",
  ]) {
    assert.equal(modelWasUnavailable(answered), false, answered);
  }
});

function installWindow(): () => void {
  const store = new Map<string, string>();
  const original = globalThis.window;
  Object.defineProperty(globalThis, "window", {
    configurable: true,
    value: {
      sessionStorage: {
        getItem: (key: string) => store.get(key) ?? null,
        setItem: (key: string, value: string) => store.set(key, value),
        removeItem: (key: string) => store.delete(key),
      },
    },
  });
  return () => {
    if (original === undefined) {
      Reflect.deleteProperty(globalThis, "window");
    } else {
      Object.defineProperty(globalThis, "window", {
        configurable: true,
        value: original,
      });
    }
  };
}

test("gap analysis hands the reply's source to its caller, not only the suggestions", async () => {
  const restoreWindow = installWindow();
  const originalFetch = globalThis.fetch;
  const suggestion: AiGapSuggestion = {
    id: "h-1",
    severity: "warning",
    message: "Step has no function tag",
  };
  let url = "";
  globalThis.fetch = async (input) => {
    url = String(input);
    return new Response(
      JSON.stringify({ suggestions: [suggestion], source: "heuristic" }),
      { status: 200, headers: { "Content-Type": "application/json" } },
    );
  };
  try {
    const result = await aiGapService.analyze("eng-1", "o2c");
    assert.match(url, /\/api\/v1\/gaps\/eng-1\/o2c\/analyze$/);
    assert.equal(result.source, "heuristic");
    assert.deepEqual(result.suggestions, [suggestion]);
  } finally {
    globalThis.fetch = originalFetch;
    restoreWindow();
  }
});

function drawer(
  modelSource: string | null,
  suggestions: AiGapSuggestion[],
  collapsible: boolean,
): string {
  return renderToStaticMarkup(
    createElement(GapSuggestionsDrawer, {
      suggestions,
      loading: false,
      modelSource,
      collapsible,
      defaultOpen: !collapsible,
    }),
  );
}

const HEURISTIC_ONLY: AiGapSuggestion[] = [
  { id: "h-1", severity: "warning", message: "Step has no function tag" },
];

test("the collapsed drawer's header says the model was unavailable", () => {
  const html = drawer("heuristic", HEURISTIC_ONLY, true);
  assert.ok(html.includes(`${GAP_MODEL_UNAVAILABLE_BADGE} · 1 warning`), html);
});

test("the open drawer says the model was unavailable, as a status, above the suggestions", () => {
  const html = drawer("heuristic", HEURISTIC_ONLY, false);
  const note = html.indexOf(GAP_MODEL_UNAVAILABLE_NOTE);
  assert.ok(note >= 0, html);
  assert.ok(html.includes('role="status"'), html);
  assert.ok(note < html.indexOf("Step has no function tag"), html);
});

test("model unavailable and nothing found is not 'edit the map'", () => {
  const html = drawer("heuristic", [], false);
  assert.ok(html.includes(GAP_MODEL_UNAVAILABLE_NOTE), html);
  assert.ok(html.includes("The rule-based checks found nothing."), html);
  assert.ok(!html.includes("Edit the process map"), html);
});

test("a model that answered with nothing reads as 'no gaps', with no unavailable note", () => {
  for (const collapsible of [true, false]) {
    const html = drawer("heuristic+ollama", [], collapsible);
    assert.ok(!html.includes(GAP_MODEL_UNAVAILABLE_BADGE), html);
    assert.ok(!html.includes(GAP_MODEL_UNAVAILABLE_NOTE), html);
  }
  assert.ok(drawer("heuristic+ollama", [], false).includes("No gaps found."));
});

test("before any analysis returns, the drawer claims neither outcome", () => {
  const html = drawer(null, [], false);
  assert.ok(html.includes("Edit the process map to receive live gap suggestions."), html);
  assert.ok(!html.includes(GAP_MODEL_UNAVAILABLE_NOTE), html);
  assert.ok(!html.includes("No gaps found."), html);
});

function initiative(source: string): Initiative {
  return {
    id: `i-${source}`,
    engagementId: "eng-1",
    name: source,
    narrative: "",
    streams: [],
    functionUnits: [],
    streamLinks: [],
    consolidates: [],
    orgImpact: {},
    applications: [],
    horizon: "now",
    status: "draft",
    source,
    editedByPerson: false,
    createdAt: "",
    updatedAt: "",
  };
}

test("initiative drafting: model unavailable with score candidates is a warning that says so", () => {
  const outcome = describeInitiativeDraft({
    source: "heuristic",
    initiatives: [initiative("heuristic"), initiative("heuristic")],
    leftOut: 0,
  });
  assert.equal(outcome.variant, "warning");
  assert.match(outcome.message, /AI model was unavailable/);
  assert.match(outcome.message, /Drafted 2 /);
});

test("initiative drafting: model unavailable and nothing drafted still says the model was unavailable", () => {
  const outcome = describeInitiativeDraft({
    source: "heuristic",
    initiatives: [],
    leftOut: 0,
  });
  assert.equal(outcome.variant, "warning");
  assert.match(outcome.message, /AI model was unavailable/);
  assert.match(outcome.message, /Nothing new was drafted/);
});

test("initiative drafting: a model that answered with nothing is not called unavailable", () => {
  const outcome = describeInitiativeDraft({
    source: "heuristic+ollama",
    initiatives: [],
    leftOut: 0,
  });
  assert.equal(outcome.variant, "info");
  assert.doesNotMatch(outcome.message, /unavailable/);
  assert.match(outcome.message, /heuristic\+ollama/);
});

test("initiative drafting: a model that answered counts its own and the score candidates apart", () => {
  const outcome = describeInitiativeDraft({
    source: "heuristic+ollama",
    initiatives: [initiative("ollama"), initiative("ollama"), initiative("heuristic")],
    leftOut: 0,
  });
  assert.equal(outcome.variant, "success");
  assert.equal(
    outcome.message,
    "AI drafted 2 initiative candidate(s) (heuristic+ollama) — 1 from alignment scores.",
  );
});

test("initiative drafting: what a person already has is not called nothing to draft", () => {
  // PB-110: a candidate with the name of a person's draft is left out.
  for (const source of ["heuristic", "heuristic+ollama"]) {
    const none = describeInitiativeDraft({ source, initiatives: [], leftOut: 1 });
    assert.doesNotMatch(none.message, /no shared low scores/, source);
    assert.match(none.message, /Nothing new was drafted/, source);
    assert.match(
      none.message,
      /1 candidate\(s\) left out: you already have a draft with that name\./,
      source,
    );
    const some = describeInitiativeDraft({
      source,
      initiatives: [initiative("heuristic")],
      leftOut: 2,
    });
    assert.match(some.message, /2 candidate\(s\) left out/, source);
  }
  const plain = describeInitiativeDraft({
    source: "heuristic",
    initiatives: [],
    leftOut: 0,
  });
  assert.doesNotMatch(plain.message, /left out/);
});

test("both screens use the one reading (implemented, and invoked)", () => {
  const process = src("components/process/process-workspace.tsx");
  assert.match(process, /<GapSuggestionsDrawer[^>]*modelSource=\{gapSource\}/);
  assert.match(process, /setGapSource\(result\.source\)/);
  assert.match(process, /setGapSource\(next\.source\)/);
  const initiatives = src("components/initiatives/initiatives-workspace.tsx");
  assert.match(initiatives, /const outcome = describeInitiativeDraft\(result\);/);
  assert.match(initiatives, /showBanner\(outcome\.variant, saved \+ outcome\.message\)/);
  // The response-level comparison lives in model-source.ts only.
  assert.doesNotMatch(initiatives, /result\.source === "heuristic"/);
});

// PB-134. Three drafting routes return `generate_json`'s provider unchanged
// (`services/api/llm.py`); their web types said "claude" | "openrouter" while
// the API sent "ollama" under the test suites' provider.

test("the web's provider names are exactly the ones generate_json returns", () => {
  // Parsed from the API, so a provider added there fails here until it is added.
  const llm = readFileSync(join(webRoot, "..", "..", "services", "api", "llm.py"), "utf8");
  const body = llm.split(/^async def generate_json\(/m)[1]?.split(/^(?:async def|def|class) /m)[0] ?? "";
  const returned = [...body.matchAll(/return await _\w+_json\([^)]*\),\s*"(\w+)"/g)].map((m) => m[1]);
  assert.ok(returned.length >= 4, `parsed ${JSON.stringify(returned)} out of generate_json`);
  assert.deepEqual([...MODEL_PROVIDERS].sort(), [...new Set(returned)].sort());
});

test("every reply that carries the bare provider is typed with it", () => {
  const service = src("lib/api/agent-service.ts");
  for (const name of ["DraftTeleologyResult", "BridgeGapsResult", "DraftBpmnEditsResult"]) {
    const body = service.match(new RegExp(`export interface ${name} \\{([\\s\\S]*?)\\n\\}`))?.[1];
    assert.ok(body, `interface ${name} not found`);
    assert.match(body, /^\s*source: ModelProvider;$/m, `${name}.source is not ModelProvider`);
  }
  assert.doesNotMatch(service, /"claude" \| "openrouter"/);
});
