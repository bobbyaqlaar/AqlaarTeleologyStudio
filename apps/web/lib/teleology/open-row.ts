import type { TeleologyObjective, TeleologyRow } from "@/lib/types";

/** What a consultant edits on a Target State row. */
export interface OutcomeFields {
  objectives: TeleologyObjective[];
  gaps: string[];
  ambitions: string[];
  orgAmbitions: TeleologyRow["orgAmbitions"];
}

/**
 * The row the editor shows, out of the active stream's rows only (PB-144): the
 * picked one, else the stream's process-wide row, else its first.
 */
export function openRow(
  streamRows: TeleologyRow[],
  pickedId: string | null,
): TeleologyRow | null {
  return (
    streamRows.find((row) => row.id === pickedId) ??
    streamRows.find((row) => !row.functionUnit) ??
    streamRows[0] ??
    null
  );
}

export function fieldsFromRow(row: TeleologyRow): OutcomeFields {
  const { objectives, gaps, ambitions, orgAmbitions } = row;
  return {
    objectives: objectives?.length
      ? objectives
      : (row.goals ?? []).map((statement, index) => ({
          id: `syn-${index}`,
          statement,
          kpi: "",
          currentValue: "",
          targetValue: "",
          horizon: "",
          ownerFunctionId: null,
        })),
    gaps,
    ambitions,
    orgAmbitions,
  };
}

/** What a save sends. An objective with no statement is not one yet. */
export function fieldsToSave(fields: OutcomeFields): OutcomeFields {
  return {
    ...fields,
    objectives: fields.objectives.filter((item) => item.statement.trim()),
  };
}

/** What a save would change on the row, or null when there is nothing. */
export function unsavedFields(
  row: TeleologyRow,
  fields: OutcomeFields,
): OutcomeFields | null {
  const toSave = fieldsToSave(fields);
  const stored = fieldsToSave(fieldsFromRow(row));
  return JSON.stringify(toSave) === JSON.stringify(stored) ? null : toSave;
}
