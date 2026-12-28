import { ORG_THEMES } from "@/lib/constants/org-themes";
import type { Initiative, InitiativeHorizon } from "@/lib/types";

/** What a consultant writes on an initiative (PB-110). */
export interface InitiativeFields {
  name: string;
  narrative: string;
  horizon: InitiativeHorizon;
  streams: string[];
  functionUnits: string[];
  /** One gap per line in the form. */
  consolidates: string[];
  orgImpact: Initiative["orgImpact"];
}

export function blankFields(activeStream: string): InitiativeFields {
  return {
    name: "",
    narrative: "",
    horizon: "next",
    streams: activeStream ? [activeStream] : [],
    functionUnits: [],
    consolidates: [],
    orgImpact: {},
  };
}

export function fieldsFromInitiative(item: Initiative): InitiativeFields {
  const { name, narrative, horizon, streams, functionUnits } = item;
  const { consolidates, orgImpact } = item;
  return {
    name,
    narrative,
    horizon,
    streams,
    functionUnits,
    consolidates,
    orgImpact,
  };
}

/** What a save sends: trimmed, with no empty line or theme. */
export function fieldsToSave(fields: InitiativeFields): InitiativeFields {
  return {
    ...fields,
    name: fields.name.trim(),
    narrative: fields.narrative.trim(),
    consolidates: fields.consolidates
      .map((line) => line.trim())
      .filter(Boolean),
    orgImpact: Object.fromEntries(
      ORG_THEMES.map(({ id }) => [id, fields.orgImpact[id]?.trim()]).filter(
        ([, text]) => text,
      ),
    ),
  };
}

/** The fields a save would change, or null when there is nothing to save. */
export function changedFields(
  opened: InitiativeFields,
  fields: InitiativeFields,
): Partial<InitiativeFields> | null {
  const toSave = fieldsToSave(fields);
  // The order in which boxes were ticked is not a change.
  const compared = (value: InitiativeFields): InitiativeFields => ({
    ...value,
    streams: [...value.streams].sort(),
    functionUnits: [...value.functionUnits].sort(),
  });
  const before = compared(fieldsToSave(opened));
  const after = compared(toSave);
  const keys = (Object.keys(after) as (keyof InitiativeFields)[]).filter(
    (key) => JSON.stringify(after[key]) !== JSON.stringify(before[key]),
  );
  return keys.length > 0
    ? Object.fromEntries(keys.map((key) => [key, toSave[key]]))
    : null;
}

/** Why the form cannot be saved yet, or null. The API checks the same. */
export function missingFrom(fields: InitiativeFields): string | null {
  if (!fields.name.trim()) {
    return "An initiative needs a name.";
  }
  if (fields.streams.length === 0) {
    return "Pick at least one process.";
  }
  return null;
}
