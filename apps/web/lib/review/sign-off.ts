import { reviewStatusLabel } from "@/lib/review/queue-status";
import { streamIsEnabled } from "@/lib/scope/stream-scope";
import type { ReviewQueueItem, ValueStream } from "@/lib/types";

export interface SignOff {
  signedOff: boolean;
  /** What the card says, in the words of the document pack. */
  message: string;
}

/** As `loaded_in_scope` in services/api/stream_scope.py: on and loaded. */
export function describeSignOff(
  streams: readonly ValueStream[],
  labelOf: (stream: ValueStream) => string,
): SignOff {
  const inScope = streams.filter(
    (stream) => streamIsEnabled(stream) && stream.baselineLoaded,
  );
  if (inScope.length === 0) {
    return {
      signedOff: false,
      message: "Not signed off. No process is in scope and loaded.",
    };
  }
  const waiting = inScope.filter(
    (stream) => stream.approvalStatus !== "approved",
  );
  if (waiting.length > 0) {
    const names = waiting.map(
      (stream) =>
        `${labelOf(stream)} (${reviewStatusLabel(stream.approvalStatus)})`,
    );
    return {
      signedOff: false,
      message: `Not signed off. Still to approve: ${names.join(", ")}.`,
    };
  }
  return {
    signedOff: true,
    message: "Signed off. Every process in scope is approved.",
  };
}

/** What the two files will hold, counted from the queue on the same page. */
export function handoffCounts(items: readonly ReviewQueueItem[]): {
  targets: number;
  initiatives: number;
} {
  return {
    targets: items.filter(
      (item) =>
        item.artefactType === "teleology_row" &&
        item.approvalStatus === "approved",
    ).length,
    initiatives: items.filter((item) => item.artefactType === "initiative")
      .length,
  };
}
