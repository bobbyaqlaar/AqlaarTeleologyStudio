import assert from "node:assert/strict";
import { test } from "node:test";

import type { ApprovalStatus, ReviewQueueItem, ValueStream } from "@/lib/types";
import { describeSignOff, handoffCounts } from "./sign-off";

function stream(
  type: string,
  approvalStatus: ApprovalStatus,
  more: Partial<ValueStream> = {},
): ValueStream {
  return {
    id: type,
    type,
    baselineId: "",
    baselineLoaded: true,
    approvalStatus,
    ...more,
  };
}

const say = (...streams: ValueStream[]) =>
  describeSignOff(streams, (item) => item.type.toUpperCase());

test("signed off only when every process in scope is approved", () => {
  assert.deepEqual(say(stream("o2c", "approved"), stream("p2p", "approved")), {
    signedOff: true,
    message: "Signed off. Every process in scope is approved.",
  });
  assert.deepEqual(
    say(
      stream("o2c", "approved"),
      stream("p2p", "in_review"),
      stream("c2m", "rejected"),
    ),
    {
      signedOff: false,
      message:
        "Not signed off. Still to approve: P2P (in review), C2M (rejected).",
    },
  );
});

test("a process that is off or not loaded is not waited for", () => {
  const out = [
    stream("p2p", "draft", { enabled: false }),
    stream("c2m", "draft", { baselineLoaded: false }),
  ];
  assert.equal(say(stream("o2c", "approved"), ...out).signedOff, true);
  // Nothing in scope is not the same as everything approved.
  assert.deepEqual(say(...out), {
    signedOff: false,
    message: "Not signed off. No process is in scope and loaded.",
  });
});

test("the counts are the approved targets and the accepted initiatives", () => {
  const items = (
    [
      ["teleology_row", "approved"],
      ["teleology_row", "in_review"],
      ["value_stream", "approved"],
      ["solution_option", "accepted"],
      ["initiative", "accepted"],
      ["initiative", "accepted"],
    ] as const
  ).map(
    ([artefactType, approvalStatus]) =>
      ({ artefactType, approvalStatus }) as ReviewQueueItem,
  );
  assert.deepEqual(handoffCounts(items), { targets: 1, initiatives: 2 });
});
