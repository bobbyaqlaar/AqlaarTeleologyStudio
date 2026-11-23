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
    continueLabel: "Continue to Sign-Off",
    progressKey: "initiatives",
    legacyProgressKey: "review",
  },
  {
    step: "handoff",
    number: 7,
    label: "Sign-Off & Handoff",
    shortLabel: "Sign-Off",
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

/** First enabled & baseline-loaded stream in engagement order. Null if none loaded. */
export function firstLoadedStream(engagement: Engagement): string | null {
  const active = engagement.valueStreams.find(
    (stream) => (stream.enabled ?? true) && stream.baselineLoaded,
  );
  if (active) {
    return active.type;
  }
  return (
    engagement.valueStreams.find((stream) => stream.baselineLoaded)?.type ??
    null
  );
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
