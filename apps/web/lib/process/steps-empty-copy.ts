export function stepsEmptyCopy(
  origin: "native" | "copied" | "custom",
  canEdit: boolean,
): string {
  if (origin === "custom") {
    return canEdit
      ? "No steps yet. Add a step below."
      : "No steps yet. Awaiting consultant setup.";
  }
  if (canEdit) {
    return "The baseline is loaded. Seed it before editing actors and dataflow. This list has not been customised.";
  }
  return "The baseline is loaded. The actor-method list has not been seeded.";
}
