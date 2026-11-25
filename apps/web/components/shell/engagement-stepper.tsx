"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { Check } from "lucide-react";
import { AuthRequiredState } from "@/components/engagements/auth-required-state";
import { LoadFailedState } from "@/components/engagements/load-failed-state";
import {
  WIZARD_PROGRESS_EVENT,
  WORKFLOW_STEPS,
  isWizardStepComplete,
  normalizeWizardStep,
  workflowStepHref,
} from "@/lib/constants/navigation";
import { stepCompleteLabel } from "@/lib/scope/step-complete-label";
import { engagementService } from "@/lib/services/engagement-service";
import {
  runWorkspaceLoad,
  type WorkspaceLoadKind,
} from "@/lib/api/workspace-load";
import type { EngagementProgress, WorkflowStep } from "@/lib/types";
import { cn } from "@/lib/utils";

interface EngagementStepperProps {
  engagementId: string;
  currentStep: WorkflowStep;
  loadedStream: string | null;
}

export function EngagementStepper({
  engagementId,
  currentStep,
  loadedStream,
}: EngagementStepperProps): React.ReactNode {
  const [progress, setProgress] = useState<EngagementProgress | null>(null);
  const [kind, setKind] = useState<WorkspaceLoadKind>("ok");
  const [loadTick, setLoadTick] = useState(0);

  const activeStep = normalizeWizardStep(currentStep);

  useEffect(() => {
    const onProgressChanged = (): void => {
      setLoadTick((value) => value + 1);
    };
    window.addEventListener(WIZARD_PROGRESS_EVENT, onProgressChanged);
    return () => {
      window.removeEventListener(WIZARD_PROGRESS_EVENT, onProgressChanged);
    };
  }, []);

  useEffect(() => {
    let cancelled = false;
    void runWorkspaceLoad(
      async () => {
        const data = await engagementService.getProgress(engagementId);
        if (!cancelled) {
          setProgress(data);
        }
      },
      (nextKind) => {
        if (!cancelled) {
          setKind(nextKind);
        }
      },
    );
    return () => {
      cancelled = true;
    };
  }, [engagementId, activeStep, loadTick]);

  if (kind === "auth") {
    return <AuthRequiredState nested title="Sign in required" />;
  }

  if (kind === "error") {
    return (
      <LoadFailedState
        nested
        title="Couldn't load this workspace"
        onRetry={() => {
          setProgress(null);
          setLoadTick((value) => value + 1);
        }}
      />
    );
  }

  if (!progress) {
    return null;
  }

  const scopeReady = progress.scope ?? progress.streams;
  const resolvedStream = loadedStream ?? progress.firstLoadedStream;

  return (
    <nav aria-label="Discovery wizard steps" className="min-w-0">
      <ol
        aria-label="Engagement progress"
        className="flex min-w-0 items-center gap-1.5 overflow-x-auto pb-1"
      >
        {WORKFLOW_STEPS.map((item, index) => {
          const isComplete = isWizardStepComplete(item, progress);
          const isCurrent = item.step === activeStep;
          const completeLabel = stepCompleteLabel(
            item.step,
            item.shortLabel,
            isComplete,
          );
          const enabled =
            item.step === "scope" ||
            item.step === "handoff" ||
            scopeReady ||
            isCurrent;

          return (
            <li key={item.step} className="flex shrink-0 items-center gap-1.5">
              {index > 0 ? (
                <div
                  aria-hidden
                  className={cn(
                    "hidden h-px w-4 sm:block lg:w-6",
                    isComplete || isCurrent ? "bg-primary" : "bg-border",
                  )}
                />
              ) : null}
              {enabled ? (
                <Link
                  href={workflowStepHref(
                    engagementId,
                    item.step,
                    resolvedStream,
                  )}
                  aria-current={isCurrent ? "step" : undefined}
                  aria-label={completeLabel ?? undefined}
                  title={completeLabel ?? undefined}
                  className={cn(
                    "flex items-center gap-2 rounded-lg px-2 py-1 transition-colors",
                    isCurrent && "bg-primary/10 ring-1 ring-primary/30",
                    !isCurrent && "hover:bg-muted/60",
                  )}
                >
                  <StepCircle
                    number={item.number}
                    isComplete={isComplete}
                    isCurrent={isCurrent}
                  />
                  <span
                    className={cn(
                      "hidden text-xs font-medium lg:inline",
                      isCurrent
                        ? "text-foreground"
                        : isComplete
                          ? "text-foreground/90"
                          : "text-muted-foreground",
                    )}
                  >
                    {item.shortLabel}
                  </span>
                </Link>
              ) : (
                <div
                  className="flex items-center gap-2 px-2 py-1 opacity-50"
                  title="Select at least one process in Step 1 first"
                >
                  <StepCircle
                    number={item.number}
                    isComplete={false}
                    isCurrent={false}
                  />
                  <span className="hidden text-xs font-medium text-muted-foreground lg:inline">
                    {item.shortLabel}
                  </span>
                </div>
              )}
            </li>
          );
        })}
      </ol>
    </nav>
  );
}

function StepCircle({
  number,
  isComplete,
  isCurrent,
}: {
  number: number;
  isComplete: boolean;
  isCurrent: boolean;
}): React.ReactNode {
  return (
    <span
      className={cn(
        "flex size-6 items-center justify-center rounded-full border text-xs font-semibold",
        isComplete && "border-primary bg-primary text-primary-foreground",
        isCurrent &&
          !isComplete &&
          "border-primary bg-background text-primary ring-2 ring-primary/30",
        !isComplete &&
          !isCurrent &&
          "border-border bg-muted text-muted-foreground",
      )}
    >
      {isComplete ? <Check className="size-3.5" aria-hidden /> : number}
    </span>
  );
}
