const SCOPED_STEPS = new Set([
  "current-flow",
  "data-model",
  "target-state",
  "gap-analysis",
]);

/** Names the check as every loaded stream. Incomplete steps keep their visible name. */
export function stepCompleteLabel(
  step: string,
  shortLabel: string,
  complete: boolean,
): string | null {
  if (!complete || !SCOPED_STEPS.has(step)) {
    return null;
  }
  return `${shortLabel}, complete for every loaded stream in scope`;
}
