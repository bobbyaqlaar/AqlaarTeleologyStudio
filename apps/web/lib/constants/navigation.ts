import { firstEnabledLoadedStream } from "@/lib/scope/stream-scope";
import type {
  Engagement,
  EngagementProgress,
  WizardStep,
  WorkflowStep,
} from "@/lib/types";

export interface WizardStepMeta {
  step: WizardStep;
  number: number;
  label: string;
  shortLabel: string;
  continueLabel: string;
  progressKey: keyof Pick<
    EngagementProgress,
    | "scope"
    | "currentFlow"
    | "dataModel"
    | "targetState"
    | "gapAnalysis"
    | "initiatives"
    | "handoff"
  >;
  legacyProgressKey: keyof Pick<
    EngagementProgress,
    "streams" | "process" | "ontology" | "teleology" | "review"
  >;
}

/** Single source of truth for the 7-step linear Consultant Discovery Wizard. */
export const WORKFLOW_STEPS: WizardStepMeta[] = [
  {
    step: "scope",
    number: 1,
    label: "Scope & Directory",
    shortLabel: "Scope",
    continueLabel: "Continue to Current Flow",
    progressKey: "scope",
    legacyProgressKey: "streams",
  },
  {
    step: "current-flow",
    number: 2,
    label: "Current Flow",
    shortLabel: "Current Flow",
    continueLabel: "Continue to Data Model",
    progressKey: "currentFlow",
    legacyProgressKey: "process",
  },
  {
    step: "data-model",
    number: 3,
    label: "Data Model & Graph",
    shortLabel: "Data Model",
    continueLabel: "Continue to Target State",
    progressKey: "dataModel",
    legacyProgressKey: "ontology",
  },
  {
    step: "target-state",
    number: 4,
    label: "Target State",
    shortLabel: "Target State",
    continueLabel: "Continue to Gap Analysis",
    progressKey: "targetState",
    legacyProgressKey: "teleology",
  },
  {
    step: "gap-analysis",
    number: 5,
    label: "Gap Analysis",
    shortLabel: "Gap Analysis",
    continueLabel: "Continue to Initiatives",
    progressKey: "gapAnalysis",
    legacyProgressKey: "teleology",
  },
  {
    step: "initiatives",
    number: 6,
    label: "Initiatives",
    shortLabel: "Initiatives",
    continueLabel: "Continue to Review",
    progressKey: "initiatives",
    legacyProgressKey: "review",
  },
  {
    // The step KEY stays "handoff": it is canonical (PB-105) and
    // normalizeWizardStep maps the `review` alias onto it. Only the words on
    // screen change. The route is /engagements/[id]/review and the screen is a
    // review queue, so until PB-105 builds /handoff the stepper must not
    // promise a sign-off and a handoff package that are not there (F13).
    // WHEN PB-105 LANDS, this label, its shortLabel and step 6's
    // continueLabel all go back to the sign-off wording. The exact strings to
    // restore are on PB-105's row in docs/PRODUCT_BACKLOG.md, not spelled out
    // here, so that S12's done-when grep for the old label over this file
    // stays satisfiable. lib/nav-truth.test.ts pins this label against the
    // review page's own title, so the two move together or the suite fails.
    step: "handoff",
    number: 7,
    label: "Review & Approve",
    shortLabel: "Review",
    continueLabel: "Finish",
    progressKey: "handoff",
    legacyProgressKey: "review",
  },
];

export const WIZARD_PROGRESS_EVENT = "ots:wizard-progress-changed";

/** Notify the header stepper to re-fetch progress after a client write. */
export function notifyWizardProgressChanged(): void {
  if (typeof window !== "undefined") {
    window.dispatchEvent(new Event(WIZARD_PROGRESS_EVENT));
  }
}

/** Normalize legacy WorkflowStep identifiers onto the 7-step WizardStep union. */
export function normalizeWizardStep(step: WorkflowStep): WizardStep {
  switch (step) {
    case "scope":
    case "streams":
      return "scope";
    case "current-flow":
    case "process":
      return "current-flow";
    case "data-model":
    case "ontology":
      return "data-model";
    case "target-state":
    case "teleology":
      return "target-state";
    case "gap-analysis":
      return "gap-analysis";
    case "initiatives":
      return "initiatives";
    case "handoff":
    case "review":
    case "connectors":
      return "handoff";
  }
}

/**
 * Whether a stepper chip is a link rather than dead text.
 *
 * Step 1 is always reachable, because it is where scope gets done. Everything
 * else waits for it — step 7 included, which used to be enabled unconditionally
 * alongside step 1 and so was the one step you could jump to from an engagement
 * with no scope at all (F14). The current step stays reachable so the chip for
 * the screen you are standing on is never dead.
 *
 * Lives here rather than inside the stepper so it can be exercised over all
 * seven steps by a test; the stepper calls it and holds no copy of the rule.
 */
export function isWizardStepReachable(
  step: WorkflowStep,
  { scopeReady, isCurrent }: { scopeReady: boolean; isCurrent: boolean },
): boolean {
  return step === "scope" || scopeReady || isCurrent;
}

/** First enabled and baseline-loaded stream. A disabled stream is not a fallback. */
export function firstLoadedStream(engagement: Engagement): string | null {
  return firstEnabledLoadedStream(engagement.valueStreams);
}

/** Canonical route for any of the 7 wizard steps (and legacy step aliases). */
export function workflowStepHref(
  engagementId: string,
  step: WorkflowStep,
  loadedStream: string | null,
): string {
  if (step === "connectors") {
    return `/engagements/${engagementId}/connectors`;
  }
  const normalized = normalizeWizardStep(step);
  switch (normalized) {
    case "scope":
      return `/engagements/${engagementId}/streams`;
    case "current-flow":
      return loadedStream
        ? `/engagements/${engagementId}/streams/${loadedStream}/process`
        : `/engagements/${engagementId}/streams`;
    case "data-model":
      return loadedStream
        ? `/engagements/${engagementId}/streams/${loadedStream}/ontology`
        : `/engagements/${engagementId}/streams`;
    case "target-state":
      return `/engagements/${engagementId}/teleology`;
    case "gap-analysis":
      return `/engagements/${engagementId}/alignment`;
    case "initiatives":
      return `/engagements/${engagementId}/initiatives`;
    case "handoff":
      return `/engagements/${engagementId}/review`;
  }
}

export function isWizardStepComplete(
  step: WizardStepMeta,
  progress: EngagementProgress,
): boolean {
  const value = progress[step.progressKey];
  if (typeof value === "boolean") {
    return value;
  }
  return progress[step.legacyProgressKey];
}

export function adjacentWizardSteps(
  current: WorkflowStep,
): { prev: WizardStepMeta | null; next: WizardStepMeta | null } {
  const normalized = normalizeWizardStep(current);
  const index = WORKFLOW_STEPS.findIndex((item) => item.step === normalized);
  if (index === -1) {
    return { prev: null, next: null };
  }
  return {
    prev: index > 0 ? WORKFLOW_STEPS[index - 1] : null,
    next: index < WORKFLOW_STEPS.length - 1 ? WORKFLOW_STEPS[index + 1] : null,
  };
}
