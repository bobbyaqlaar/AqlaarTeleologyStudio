import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { test } from "node:test";

import {
  WORKSHOP_RAILS,
  nextOpenRail,
  railVisibilityClass,
  type WorkshopRail,
} from "./rails";

const root = join(dirname(fileURLToPath(import.meta.url)), "..", "..");

const WORKSPACE = "components/workshop/workshop-workspace.tsx";

function src(rel: string): string {
  const text = readFileSync(join(root, rel), "utf8");
  // So a moved or emptied file cannot pass the assertions below vacuously
  // (`test-that-cannot-fail`). workshop-workspace.tsx is ~900 lines today.
  assert.ok(text.length > 10000, `${rel} read as ${text.length} chars`);
  return text;
}

/**
 * F16. Below 1280px the Ask rail — the prompt engine that drives the
 * facilitation — was hidden by `xl:block` with no control anywhere that could
 * bring it back. The agenda rail had the same defect one breakpoint lower
 * (`lg:block`, so hidden below 1024px). A rail is "reachable" when some state
 * the facilitator can reach from the header renders it with no breakpoint
 * condition at all.
 */
test("the ask rail has an entry point at every width", () => {
  // The verdict, from the function the component calls. "block" with no
  // `hidden` and no `<breakpoint>:` prefix is the only class string that is
  // true at every viewport width.
  assert.equal(railVisibilityClass("ask", "ask"), "block");

  // Same for the other two, named one by one rather than looped over the
  // array, so renaming a rail cannot quietly drop one of these.
  assert.equal(railVisibilityClass("agenda", "agenda"), "block");
  assert.equal(railVisibilityClass("parkingLot", "parkingLot"), "block");

  const text = src(WORKSPACE);

  // The header carries a control per rail that reaches that state.
  assert.match(text, /toggleRail\("ask"\)/, "no header toggle for the ask rail");
  assert.match(
    text,
    /toggleRail\("agenda"\)/,
    "no header toggle for the agenda rail",
  );
  assert.match(
    text,
    /toggleRail\("parkingLot"\)/,
    "no header toggle for the parking lot",
  );

  // Each of the three asides asks the function rather than hard-coding a
  // breakpoint, so a rail cannot be given back an unconditional `xl:block`
  // without this failing.
  assert.equal(
    text.match(/railVisibilityClass\(/g)?.length,
    3,
    "expected all three rails to delegate their visibility",
  );
  assert.doesNotMatch(
    text,
    /\bxl:block\b/,
    "the ask rail still hard-codes xl:block",
  );
  assert.doesNotMatch(
    text,
    /\blg:block\b/,
    "the agenda rail still hard-codes lg:block",
  );
});

/**
 * 224px of agenda + 320px of Ask + 320px of parking lot is 864px of rails. On
 * a 1280px projector that leaves the stage — the thing the room is looking at —
 * about 400px. At 2xl (1536px) there is room for the defaults, so they stand.
 */
test("below 2xl only the opened rail takes room from the stage", () => {
  const pairs: [WorkshopRail, WorkshopRail][] = [
    ["agenda", "ask"],
    ["agenda", "parkingLot"],
    ["ask", "agenda"],
    ["ask", "parkingLot"],
    ["parkingLot", "agenda"],
    ["parkingLot", "ask"],
  ];
  for (const [rail, opened] of pairs) {
    const cls = railVisibilityClass(rail, opened);
    assert.match(
      cls,
      /^hidden\b/,
      `${rail} is on screen below 2xl while ${opened} is open: ${cls}`,
    );
    for (const token of cls.split(" ").slice(1)) {
      assert.ok(
        token.startsWith("2xl:"),
        `${rail} comes back at ${token} while ${opened} is open`,
      );
    }
  }
});

/**
 * The toggle is additive on a narrow screen and must not be subtractive on a
 * wide one: with nothing opened, every rail keeps exactly the width behaviour
 * it had before this slice.
 */
test("with no rail opened each rail keeps the width it had before", () => {
  assert.equal(railVisibilityClass("agenda", null), "hidden lg:block");
  assert.equal(railVisibilityClass("ask", null), "hidden xl:block");
  assert.equal(railVisibilityClass("parkingLot", null), "hidden");
});

test("opening a rail closes the other two", () => {
  assert.deepEqual([...WORKSHOP_RAILS], ["agenda", "ask", "parkingLot"]);

  // Opening from rest.
  assert.equal(nextOpenRail(null, "ask"), "ask");
  assert.equal(nextOpenRail(null, "agenda"), "agenda");
  assert.equal(nextOpenRail(null, "parkingLot"), "parkingLot");

  // Opening one while another is open replaces it — never two at once.
  assert.equal(nextOpenRail("agenda", "ask"), "ask");
  assert.equal(nextOpenRail("ask", "parkingLot"), "parkingLot");
  assert.equal(nextOpenRail("parkingLot", "agenda"), "agenda");

  // Clicking the open one closes it, back to the breakpoint defaults.
  assert.equal(nextOpenRail("ask", "ask"), null);
  assert.equal(nextOpenRail("agenda", "agenda"), null);
  assert.equal(nextOpenRail("parkingLot", "parkingLot"), null);
});
