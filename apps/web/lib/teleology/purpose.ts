import { ORG_THEMES } from "@/lib/constants/org-themes";
import { NOTE_LENGTH } from "@/lib/initiatives/initiative-form";
import type {
  ClientPurpose,
  ClientPurposeWrite,
  OrgAmbitions,
  OrgTheme,
} from "@/lib/types";

export const LINES = 20; // verdicts_router.LINES

/** What the dialog holds: for each business value, one sentence per line. */
export interface PurposeFields {
  statement: string;
  ambitions: Record<OrgTheme, string>;
}

function forEachValue<T>(make: (id: OrgTheme) => T): Record<OrgTheme, T> {
  return Object.fromEntries(
    ORG_THEMES.map(({ id }) => [id, make(id)]),
  ) as Record<OrgTheme, T>;
}

function sentences(text: string): string[] {
  return text
    .split("\n")
    .map((line) => line.trim())
    .filter(Boolean);
}

export function fieldsFromPurpose(purpose: ClientPurpose | null): PurposeFields {
  return {
    statement: purpose?.statement ?? "",
    ambitions: forEachValue((id) => purpose?.ambitions[id].join("\n") ?? ""),
  };
}

/** What a save sends, with the version that was `opened`. */
export function purposeToSave(
  opened: ClientPurpose | null,
  fields: PurposeFields,
): ClientPurposeWrite {
  const ambitions: OrgAmbitions = forEachValue((id) =>
    sentences(fields.ambitions[id]),
  );
  return {
    statement: fields.statement.trim(),
    ambitions,
    expectedUpdatedAt: opened?.updatedAt ?? null,
  };
}

/** Why it cannot be saved yet, or null. The API checks the same. */
export function purposeProblem(fields: PurposeFields): string | null {
  if (!fields.statement.trim()) {
    return "Write the purpose first.";
  }
  for (const { id, label } of ORG_THEMES) {
    const lines = sentences(fields.ambitions[id]);
    if (lines.length > LINES) {
      return `${label}: at most ${LINES} lines.`;
    }
    if (lines.some((line) => line.length > NOTE_LENGTH)) {
      return `${label}: a line can have at most ${NOTE_LENGTH} characters.`;
    }
  }
  return null;
}
