import assert from "node:assert/strict";
import { test } from "node:test";

import {
  baselineTally,
  firstEnabledLoadedStream,
  streamIsEnabled,
} from "./stream-scope";

test("enabled false is off and a missing flag stays on", () => {
  assert.equal(streamIsEnabled({ enabled: false }), false);
  assert.equal(streamIsEnabled({}), true);
  assert.equal(streamIsEnabled({ enabled: true }), true);
});

test("a disabled loaded stream is not the first stream", () => {
  assert.equal(
    firstEnabledLoadedStream([
      { type: "o2c", enabled: false, baselineLoaded: true },
      { type: "p2p", enabled: true, baselineLoaded: true },
    ]),
    "p2p",
  );
  assert.equal(
    firstEnabledLoadedStream([
      { type: "o2c", enabled: false, baselineLoaded: true },
    ]),
    null,
  );
});

test("the baseline tally does not invent a denominator of 5", () => {
  assert.deepEqual(baselineTally([]), { loaded: 0, inScope: 0 });
  assert.deepEqual(
    baselineTally([
      { enabled: false, baselineLoaded: true },
      { enabled: true, baselineLoaded: true },
      { enabled: true, baselineLoaded: false },
    ]),
    { loaded: 1, inScope: 2 },
  );
});
