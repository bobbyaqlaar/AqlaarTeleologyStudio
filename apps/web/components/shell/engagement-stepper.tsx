"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { Check } from "lucide-react";
import { AuthRequiredState } from "@/components/engagements/auth-required-state";
import { LoadFailedState } from "@/components/engagements/load-failed-state";
import { WORKFLOW_STEPS, workflowStepHref } from "@/lib/constants/navigation";
import { engagementService } from "@/lib/services/engagement-service";
import { runWorkspaceLoad, type WorkspaceLoadKind } from "@/lib/api/workspace-load";
import type { EngagementProgress, ValueStreamType, WorkflowStep } from "@/lib/types";
import { cn } from "@/lib/utils";

interface EngagementStepperProps {
  engagementId: string;
  currentStep: WorkflowStep;
  loadedStream: ValueStreamType | null;
}

export function EngagementStepper({
  engagementId,
  currentStep,
  loadedStream,
}: EngagementStepperProps): React.ReactNode {
  const [progress, setProgress] = useState<EngagementProgress | null>(null);
  const [kind, setKind] = useState<WorkspaceLoadKind>("ok");
  const [loadTick, setLoadTick] = useState(0);

  useEffect(() => {
    let cancelled = false;
    void runWorkspaceLoad(async () => {
      const data = await engagementService.getProgress(engagementId);
      if (!cancelled) {
        setProgress(data);
      }
    }, (nextKind) => {
      if (!cancelled) {
        setKind(nextKind);
      }
    });
    return () => {
      cancelled = true;
    };
  }, [engagementId, currentStep, loadTick]);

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

  const streamsLoaded = progress.streams;

  return (
    <ol
      aria-label="Engagement progress"
      className="flex min-w-0 items-center gap-2 overflow-x-auto pb-1"
    >
      {WORKFLOW_STEPS.map((item, index) => {
        // Completion comes from real artefact state, never from position.
        const isComplete = progress[item.step];
        const isCurrent = item.step === currentStep;
        // Streams is always reachable; process/ontology/teleology need a
        // loaded baseline; connectors (optional) and review are always open.
        const enabled =
          item.step === "streams" ||
          item.step === "connectors" ||
          item.step === "review" ||
          streamsLoaded ||
          isCurrent;

        return (
          <li key={item.step} className="flex shrink-0 items-center gap-2">
            {index > 0 ? (
              <div
                className={cn(
                  "hidden h-px w-6 sm:block md:w-10",
                  isComplete || isCurrent ? "bg-primary" : "bg-border",
                )}
              />
            ) : null}
            {enabled ? (
              <Link
                href={workflowStepHref(
                  engagementId,
                  item.step,
                  loadedStream,
                )}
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
                    "hidden text-xs font-medium md:inline",
                    !isCurrent && !isComplete && "text-muted-foreground",
                  )}
                >
                  {item.label}
                </span>
              </Link>
            ) : (
              <div
                className="flex items-center gap-2 px-2 py-1 opacity-50"
                title="Load a value stream baseline first"
              >
                <StepCircle
                  number={item.number}
                  isComplete={false}
                  isCurrent={false}
                />
                <span className="hidden text-xs font-medium text-muted-foreground md:inline">
                  {item.label}
                </span>
              </div>
            )}
          </li>
        );
      })}
    </ol>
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
        "flex size-7 items-center justify-center rounded-full border text-xs font-semibold",
        isComplete && "border-primary bg-primary text-primary-foreground",
        isCurrent &&
          !isComplete &&
          "border-primary bg-background text-primary ring-2 ring-primary/30",
        !isComplete &&
          !isCurrent &&
          "border-border bg-muted text-muted-foreground",
      )}
    >
      {isComplete ? <Check className="size-3.5" /> : number}
    </span>
  );
}
