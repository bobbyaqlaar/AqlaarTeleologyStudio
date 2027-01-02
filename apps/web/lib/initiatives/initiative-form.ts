import { ORG_THEMES, type OrgThemeMeta } from "@/lib/constants/org-themes";
import type {
  ApplicationEffect,
  Initiative,
  InitiativeApplication,
  InitiativeHorizon,
} from "@/lib/types";

/** What an initiative does to an application, in the order it is shown. */
export const EFFECTS: { id: ApplicationEffect; label: string }[] = [
  { id: "replaces", label: "Replaces" },
  { id: "changes", label: "Changes" },
];
export const NOTE_LENGTH = 500; // inventory_store.NOTE_LENGTH

/** One that was picked. `effect` is null until the person has said which. */
export interface PickedApplication
  extends Pick<InitiativeApplication, "applicationId" | "note"> {
  effect: ApplicationEffect | null;
}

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
  applications: PickedApplication[];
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
    applications: [],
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
    applications: item.applications.map(({ applicationId, effect, note }) => ({
      applicationId,
      effect,
      note,
    })),
  };
}

/** The business values an initiative names, in their order. */
export function namedValues(
  orgImpact: Initiative["orgImpact"],
): { value: OrgThemeMeta; effect: string }[] {
  return ORG_THEMES.flatMap((value) => {
    const effect = orgImpact[value.id]?.trim();
    return effect ? [{ value, effect }] : [];
  });
}

/** Said, and never enforced: it can be saved and accepted without one (PB-109). */
export const NO_VALUE_NAMED = "No business value named";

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
      namedValues(fields.orgImpact).map(({ value, effect }) => [
        value.id,
        effect,
      ]),
    ),
    applications: fields.applications.map((item) => ({
      ...item,
      note: item.note.trim(),
    })),
  };
}

/** The fields a save would change, or null when there is nothing to save. */
export function changedFields(
  opened: InitiativeFields,
  fields: InitiativeFields,
): Partial<InitiativeFields> | null {
  const toSave = fieldsToSave(fields);
  // The order in which things were picked is not a change.
  const compared = (value: InitiativeFields): InitiativeFields => ({
    ...value,
    streams: [...value.streams].sort(),
    functionUnits: [...value.functionUnits].sort(),
    applications: [...value.applications].sort((a, b) =>
      a.applicationId < b.applicationId ? -1 : 1,
    ),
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
  if (fields.applications.some((item) => item.effect === null)) {
    return "Say whether it replaces or changes each application.";
  }
  return null;
}
