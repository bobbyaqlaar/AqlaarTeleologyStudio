import type { FunctionalUnit } from "@/lib/types";

export interface ScopedEditActor {
  canEditAll: boolean;
  functionUnits: FunctionalUnit[];
}

/** Stream-level / null unit: any scoped actor; else must include unit. */
export function canEditUnit(
  actor: ScopedEditActor,
  functionUnit: string | null | undefined,
): boolean {
  if (actor.canEditAll) {
    return true;
  }
  if (functionUnit == null) {
    return true;
  }
  return actor.functionUnits.includes(functionUnit as FunctionalUnit);
}

/** Untagged elements: consultant only. */
export function canEditElement(
  actor: ScopedEditActor,
  functionUnit: string | null | undefined,
): boolean {
  if (actor.canEditAll) {
    return true;
  }
  if (functionUnit == null) {
    return false;
  }
  return actor.functionUnits.includes(functionUnit as FunctionalUnit);
}
