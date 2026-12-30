import { BackendApiError } from "@/lib/api/backend";
import type { OwlClass, ShaclViolation } from "@/lib/types";

/** What a person writes about a business concept. No owner is `""`. */
export interface ConceptFields {
  label: string;
  functionUnit: string;
}

export const BLANK_CONCEPT: ConceptFields = { label: "", functionUnit: "" };

export function fieldsFromConcept(concept: OwlClass): ConceptFields {
  return { label: concept.label, functionUnit: concept.functionUnit ?? "" };
}

/** The fields that differ from what is stored, or null when none does. */
export function changedConceptFields(
  stored: OwlClass,
  fields: ConceptFields,
): Partial<ConceptFields> | null {
  const before = fieldsFromConcept(stored);
  const changed: Partial<ConceptFields> = {};
  if (fields.label !== before.label) {
    changed.label = fields.label;
  }
  if (fields.functionUnit !== before.functionUnit) {
    changed.functionUnit = fields.functionUnit;
  }
  return Object.keys(changed).length > 0 ? changed : null;
}

export interface ConceptFailure {
  variant: "warning" | "error";
  title: string;
  message: string;
  violations: ShaclViolation[];
}

/** The API's own words: only it knows that the change is stored (PB-175). */
function savedButNotRecorded(error: unknown): ConceptFailure | null {
  return error instanceof BackendApiError && error.saved
    ? {
        variant: "error",
        title: "Saved, but not recorded",
        message: error.message,
        violations: [],
      }
    : null;
}

/**
 * Why a concept was not stored. `undone` says what did not happen, for example
 * "“Claim” was not added".
 *
 * A refusal is certain. When the service did not answer, the write may still
 * have landed, so that case does not say that it did not (S16).
 */
export function describeConceptFailure(
  undone: string,
  error: unknown,
): ConceptFailure {
  if (error instanceof BackendApiError && error.violations?.length) {
    return {
      variant: "warning",
      title: "Refused by the data model rules",
      message: `${undone}. It breaks the data model rules listed here.`,
      violations: error.violations,
    };
  }
  if (
    error instanceof BackendApiError &&
    error.status >= 400 &&
    error.status < 500
  ) {
    return {
      variant: "warning",
      title: "Not stored",
      message: `${undone}. ${error.message}`,
      violations: [],
    };
  }
  return (
    savedButNotRecorded(error) ?? {
      variant: "error",
      title: "Data service unavailable",
      message:
        "The data service did not answer, so your change may not have been " +
        "stored. Your text is still here: try again in a moment.",
      violations: [],
    }
  );
}

/** Why a concept was not removed. Without an answer, it may have been (PB-156). */
export function describeRemovalFailure(
  label: string,
  error: unknown,
): ConceptFailure {
  if (
    error instanceof BackendApiError &&
    error.status >= 400 &&
    error.status < 500
  ) {
    return {
      variant: "warning",
      title: "Nothing was removed",
      message: error.message,
      violations: [],
    };
  }
  return (
    savedButNotRecorded(error) ?? {
      variant: "error",
      title: "Data service unavailable",
      message:
        `The data service did not answer, so “${label}” may or may not have ` +
        "been removed. Reload the page in a moment to see.",
      violations: [],
    }
  );
}
