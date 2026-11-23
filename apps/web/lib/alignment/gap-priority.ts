import type { AlignmentUnit } from "@/lib/types";

/** Lowest alignment score first — biggest gaps float to the top. */
export function prioritizeGapUnits(units: AlignmentUnit[]): AlignmentUnit[] {
  return [...units].sort((a, b) => {
    if (a.score !== b.score) {
      return a.score - b.score;
    }
    const aKey = a.functionUnit ?? "";
    const bKey = b.functionUnit ?? "";
    return aKey.localeCompare(bKey);
  });
}
