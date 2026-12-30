import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { test } from "node:test";
import {
  isWizardStepReachable,
  WORKFLOW_STEPS,
  workflowStepHref,
} from "./constants/navigation";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");

function src(rel: string): string {
  return readFileSync(join(root, rel), "utf8");
}

test("current-flow and data-model hrefs use loaded stream and fall back to Step 1", () => {
  assert.equal(
    workflowStepHref("eng-1", "current-flow", "p2p"),
    "/engagements/eng-1/streams/p2p/process",
  );
  assert.equal(
    workflowStepHref("eng-1", "data-model", "p2p"),
    "/engagements/eng-1/streams/p2p/ontology",
  );
  assert.equal(
    workflowStepHref("eng-1", "process", "p2p"),
    "/engagements/eng-1/streams/p2p/process",
  );
  assert.equal(
    workflowStepHref("eng-1", "ontology", "p2p"),
    "/engagements/eng-1/streams/p2p/ontology",
  );
  assert.equal(
    workflowStepHref("eng-1", "current-flow", null),
    "/engagements/eng-1/streams",
  );
  assert.equal(
    workflowStepHref("eng-1", "gap-analysis", "p2p"),
    "/engagements/eng-1/alignment",
  );
  assert.equal(
    workflowStepHref("eng-1", "initiatives", "p2p"),
    "/engagements/eng-1/initiatives",
  );
  assert.equal(
    workflowStepHref("eng-1", "handoff", "p2p"),
    "/engagements/eng-1/handoff",
  );
});

test("stepper and wizard footer reuse workflowStepHref; nav process path is not hardcoded o2c", () => {
  const nav = src("lib/constants/navigation.ts");
  const stepper = src("components/shell/engagement-stepper.tsx");
  const footer = src("components/shell/wizard-footer.tsx");
  assert.match(nav, /export function firstLoadedStream/);
  assert.match(nav, /export function workflowStepHref/);
  assert.doesNotMatch(nav, /streams\/o2c\/process/);
  assert.doesNotMatch(nav, /streams\/o2c\/ontology/);
  assert.match(stepper, /workflowStepHref/);
  assert.doesNotMatch(stepper, /function stepHref/);
  assert.match(footer, /workflowStepHref/);
});

// ── F1 · the presenter and the standards comparison were unreachable ─────────
//
// Plan S6 of docs/superpowers/plans/2026-12-04-workshop-journey-remediation.md.
// These live here, not in a new lib/constants/navigation.test.ts and
// lib/shell/present-link.test.ts as that plan's Tests block names, because this
// file already exists, already owns "the navigation tells the truth", and
// already has `src()` — two new files would be a third and fourth copy of the
// same boilerplate (`search-before-writing`, `no-copy-paste`). The test NAMES
// are the plan's, so its done-when stays checkable by name.

/** Every `.ts`/`.tsx` file under the app's own source roots, with its path. */
function sourceFiles(): { path: string; text: string }[] {
  const found: { path: string; text: string }[] = [];
  const walk = (rel: string): void => {
    for (const entry of readdirSync(join(root, rel), { withFileTypes: true })) {
      const next = `${rel}/${entry.name}`;
      if (entry.isDirectory()) {
        walk(next);
      } else if (entry.name.endsWith(".ts") || entry.name.endsWith(".tsx")) {
        found.push({ path: next, text: src(next) });
      }
    }
  };
  for (const dir of ["app", "components", "lib"]) {
    walk(dir);
  }
  return found;
}

test("every WORKFLOW_STEPS entry resolves to a route", () => {
  // First, so an emptied array cannot pass the loop vacuously
  // (`test-that-cannot-fail`). Seven is the locked order lib/nav-ia.test.ts pins.
  assert.equal(WORKFLOW_STEPS.length, 7);
  for (const meta of WORKFLOW_STEPS) {
    const href = workflowStepHref("eng-x", meta.step, "o2c");
    assert.equal(typeof href, "string", `${meta.step} returned no string`);
    assert.ok(
      href.startsWith("/engagements/eng-x/"),
      `${meta.step} resolved to ${href}`,
    );
  }
});

test("the header offers a route to the presenter on engagement routes", () => {
  // A source-text assertion on purpose: `npm test` is `tsx --test` over lib/
  // with no DOM renderer, so nothing here can mount AppHeader and read the
  // rendered anchor. This pins the href, the data-slot and the accessible name
  // as written; whether the control is reachable by keyboard and visible at a
  // real viewport is declared in the review record, not implied by this test.
  const header = src("components/shell/app-header.tsx");
  assert.match(header, /\/engagements\/\$\{engagementId\}\/workshop/);
  assert.match(header, /data-slot="present-link"/);
  assert.match(header, /aria-label="Present this engagement"/);
  // Only on an engagement route: the header renders with no engagementId on
  // /engagements, where a Present link would point at `/engagements/undefined`.
  assert.match(header, /engagementId \? \(/);
});

test("the gap-analysis screen offers a route to the baseline comparison", () => {
  // The other half of F1, and not in plan S6's Tests block: an unasserted link
  // is the next regression (`gate-integrity`). Reality is step 5's "coupled
  // compare" per wizard-step5-gap-analysis.md:50, so the route is asserted on
  // the step-5 workspace, not on the header.
  const workspace = src("components/alignment/alignment-workspace.tsx");
  assert.match(workspace, /\/engagements\/\$\{engagementId\}\/reality/);
  assert.match(workspace, /Compare against the loaded baseline/);
});

test("no component imports the deleted objectives context panel", () => {
  // Both needles are BUILT, not written, so this file does not contain either
  // literal and the sweep can read every source file including itself. The
  // alternative — skipping this file by name — is a guard exempting itself
  // (`test-that-cannot-fail`), and it would stop catching a real reference that
  // someone later added to a test.
  const modulePath = ["objectives", "context", "panel"].join("-");
  const identifier = `Objectives${"Context"}Panel`;

  const files = sourceFiles();
  // `check-that-fires-on-everything`: an empty walk would report a clean sweep
  // having read nothing. 100 is well under the real count and well over zero.
  assert.ok(files.length > 100, `walked only ${files.length} source files`);

  const byPath = files
    .filter((file) => file.path.includes(modulePath))
    .map((file) => file.path);
  assert.deepEqual(byPath, [], "the orphaned panel is still on disk");

  // Both spellings. The deleted file never contained the kebab-case form — only
  // its filename did — so a text-only sweep read clean while it was still there.
  const byText = files
    .filter(
      (file) =>
        file.text.includes(identifier) || file.text.includes(modulePath),
    )
    .map((file) => file.path);
  assert.deepEqual(byText, [], "something still references the orphaned panel");
});

// ── F13 · step 7 was named for a screen that does not exist ──────────────────
// ── F14 · and it was the one step you could jump to before Step 1 was done ───
//
// Plan S12. These live here, not in a new lib/constants/navigation.test.ts as
// that plan names, because no such file exists and neither does any stepper or
// shell test file — this one already owns "the navigation tells the truth" and
// already has src() (`search-before-writing`, `no-redundant-artifacts`). The
// test NAMES are the plan's, so its done-when stays checkable by name.

test("the stepper label matches the screen title", () => {
  const step7 = WORKFLOW_STEPS[WORKFLOW_STEPS.length - 1];
  assert.equal(step7.step, "handoff", "step 7 is no longer the handoff step");

  // Read as text: `npm test` has no renderer, so the page's title prop is
  // pinned where it is written rather than where it is painted.
  const page = src("app/engagements/[id]/handoff/page.tsx");
  const title = page.match(/title="([^"]+)"/);
  assert.ok(title, "the handoff page no longer sets a title");
  assert.equal(
    step7.label,
    title[1],
    "the stepper promises one screen and the screen calls itself another",
  );

  // The step KEY is canonical (PB-105) and normalizeWizardStep maps the
  // `review` alias onto it. Renaming the label must not rename the key.
  assert.match(
    src("lib/constants/navigation.ts"),
    /step: "handoff",/,
    "the handoff step key was renamed — PB-105 treats it as canonical",
  );

  // Step 6's Continue button names step 7. It is the same promise, made one
  // screen earlier, and it is on the Initiatives screen.
  const nav = src("lib/constants/navigation.ts");
  assert.ok(
    nav.includes(`continueLabel: "Continue to ${step7.shortLabel}"`),
    `step 6 still promises a different screen than "${step7.shortLabel}"`,
  );
});

test("only scope is reachable before scope is ready", () => {
  // First, so an emptied array cannot pass the loop vacuously
  // (`test-that-cannot-fail`). Seven is the locked order lib/nav-ia.test.ts pins.
  assert.equal(WORKFLOW_STEPS.length, 7);

  const reachable = WORKFLOW_STEPS.filter((meta) =>
    isWizardStepReachable(meta.step, { scopeReady: false, isCurrent: false }),
  ).map((meta) => meta.step);

  // By NAME, not by count: "exactly one" is also true of the wrong one.
  assert.deepEqual(
    reachable,
    ["scope"],
    "a step other than Step 1 is reachable before scope is ready",
  );

  // Scope ready opens all seven; the current step is always its own link, so
  // the chip for the screen you are on is never dead.
  assert.equal(
    WORKFLOW_STEPS.filter((meta) =>
      isWizardStepReachable(meta.step, { scopeReady: true, isCurrent: false }),
    ).length,
    7,
  );
  assert.equal(
    isWizardStepReachable("handoff", { scopeReady: false, isCurrent: true }),
    true,
  );

  // The stepper must USE it, or the export is decoration.
  const stepper = src("components/shell/engagement-stepper.tsx");
  assert.match(stepper, /isWizardStepReachable\(/);
  assert.doesNotMatch(
    stepper,
    /item\.step === "handoff"/,
    "step 7 is still unconditionally enabled (F14)",
  );
});
