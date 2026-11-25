/** Links stored against ids that are not steps in this process. */
export function missingProcessLinks(
  linkedIds: readonly string[],
  taskIds: ReadonlySet<string>,
): string[] {
  return linkedIds.filter((id) => id.trim().length > 0 && !taskIds.has(id));
}

/** Blank, missing, and present are different. A label is not an id. */
export function bpmnStepStatus(
  targetField: string,
  taskIds: ReadonlySet<string>,
): "unmapped" | "conflict" | "ready" {
  if (targetField.trim().length === 0) {
    return "unmapped";
  }
  if (!taskIds.has(targetField)) {
    return "conflict";
  }
  return "ready";
}
