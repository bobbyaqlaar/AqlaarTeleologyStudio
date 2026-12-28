import type { DraftInitiativesResult } from "@/lib/api/agent-service";

/**
 * The response-level `source` of the two fail-open model routes, `gaps/analyze`
 * and `draft-initiatives` (PB-131): exactly `"heuristic"` means the model
 * produced nothing usable and the API logged why; any other value names the
 * model that answered (`heuristic+ollama`, `heuristic+llm`, …), even when the
 * answer added nothing. This is the only place the web reads that contract
 * (PB-133).
 */
export const MODEL_UNAVAILABLE_SOURCE = "heuristic";

export function modelWasUnavailable(source: string): boolean {
  return source === MODEL_UNAVAILABLE_SOURCE;
}

/**
 * The providers `generate_json` names (`services/api/llm.py`). Routes that pass
 * its `source` through unchanged — draft-teleology, bridge-gaps,
 * draft-bpmn-edits — send one of these, and nothing else (PB-134).
 *
 * `stub` is not a model: it is the e2e suite's fixed answers (PB-129), and the
 * API refuses to start with it outside a dev profile. It is shown on screen as
 * itself, `(stub)`, so nobody reads its text as an AI draft.
 */
export const MODEL_PROVIDERS = [
  "ollama",
  "stub",
  "openrouter",
  "claude",
] as const;
export type ModelProvider = (typeof MODEL_PROVIDERS)[number];

/**
 * A different reading of the same string: an *initiative's* own `source` is
 * `"heuristic"` when it was drafted from alignment scores rather than by a
 * model. Named apart so the two meanings cannot be swapped silently.
 */
export const SCORE_CANDIDATE_SOURCE = "heuristic";

export const GAP_MODEL_UNAVAILABLE_BADGE = "AI unavailable";
export const GAP_MODEL_UNAVAILABLE_NOTE =
  "The AI model was unavailable, so only the rule-based checks ran.";

export interface GapAnalysisState {
  unavailable: boolean;
  /** What the drawer says when it has no suggestions to list. */
  emptyText: string;
}

/**
 * `source` is `null` until an analysis has returned. Three states, three
 * renderings: not analysed yet, the model answered with nothing, and the model
 * was unavailable.
 */
export function describeGapAnalysis(source: string | null): GapAnalysisState {
  if (source === null) {
    return {
      unavailable: false,
      emptyText: "Edit the process map to receive live gap suggestions.",
    };
  }
  if (modelWasUnavailable(source)) {
    return {
      unavailable: true,
      emptyText: "The rule-based checks found nothing.",
    };
  }
  return { unavailable: false, emptyText: "No gaps found." };
}

/** The banner variants a draft can end in; an HTTP failure is the caller's `error`. */
export interface DraftOutcome {
  variant: "success" | "info" | "warning";
  message: string;
}

export function describeInitiativeDraft(
  result: Pick<DraftInitiativesResult, "initiatives" | "source" | "leftOut">,
): DraftOutcome {
  const count = result.initiatives.length;
  const fromScores = result.initiatives.filter(
    (item) => item.source === SCORE_CANDIDATE_SOURCE,
  ).length;
  const leftOut =
    result.leftOut > 0
      ? ` ${result.leftOut} candidate(s) left out: you already have a draft with that name.`
      : "";
  if (modelWasUnavailable(result.source)) {
    return {
      variant: "warning",
      message:
        count > 0
          ? `The AI model was unavailable. Drafted ${count} initiative candidate(s) from alignment scores only.${leftOut}`
          : leftOut
            ? `The AI model was unavailable. Nothing new was drafted.${leftOut}`
            : "The AI model was unavailable, and there are no shared low scores across processes. Nothing new was drafted.",
    };
  }
  if (count === 0) {
    return {
      variant: "info",
      message: leftOut
        ? `The AI model (${result.source}) answered. Nothing new was drafted.${leftOut}`
        : `The AI model (${result.source}) proposed nothing new, and there are no shared low scores across processes. Nothing new was drafted.`,
    };
  }
  return {
    variant: "success",
    message: `AI drafted ${count - fromScores} initiative candidate(s) (${result.source}) — ${fromScores} from alignment scores.${leftOut}`,
  };
}
