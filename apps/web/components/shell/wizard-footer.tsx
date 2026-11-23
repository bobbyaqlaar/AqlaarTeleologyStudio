"use client";

import Link from "next/link";
import { ArrowLeft, ArrowRight, Loader2 } from "lucide-react";
import { Button, buttonVariants } from "@/components/ui/button";
import {
  WORKFLOW_STEPS,
  adjacentWizardSteps,
  normalizeWizardStep,
  workflowStepHref,
} from "@/lib/constants/navigation";
import type { WorkflowStep } from "@/lib/types";
import { cn } from "@/lib/utils";

export interface WizardFooterProps {
  engagementId: string;
  currentStep: WorkflowStep;
  loadedStream: string | null;
  backHref?: string | null;
  backLabel?: string;
  continueHref?: string | null;
  continueLabel?: string;
  onContinue?: () => void | Promise<void>;
  continueDisabled?: boolean;
  continueBusy?: boolean;
  continueHint?: string | null;
}

/** Single bottom Back / Continue CTA bar shared by all 7 wizard steps. */
export function WizardFooter({
  engagementId,
  currentStep,
  loadedStream,
  backHref,
  backLabel,
  continueHref,
  continueLabel,
  onContinue,
  continueDisabled = false,
  continueBusy = false,
  continueHint = null,
}: WizardFooterProps): React.ReactNode {
  const normalized = normalizeWizardStep(currentStep);
  const currentMeta = WORKFLOW_STEPS.find((item) => item.step === normalized);
  const { prev, next } = adjacentWizardSteps(normalized);

  const resolvedBackHref =
    backHref !== undefined
      ? backHref
      : prev
        ? workflowStepHref(engagementId, prev.step, loadedStream)
        : null;
  const resolvedBackLabel =
    backLabel ?? (prev ? `Back to ${prev.shortLabel}` : "Back");

  const resolvedContinueHref =
    continueHref !== undefined
      ? continueHref
      : next
        ? workflowStepHref(engagementId, next.step, loadedStream)
        : null;
  const resolvedContinueLabel =
    continueLabel ?? currentMeta?.continueLabel ?? "Continue";

  const needsStream =
    next !== null &&
    (next.step === "current-flow" || next.step === "data-model") &&
    !loadedStream;
  const effectiveDisabled = continueDisabled || continueBusy || needsStream;

  return (
    <footer
      data-slot="wizard-footer"
      className="sticky bottom-0 z-20 shrink-0 border-t border-border bg-background/95 backdrop-blur supports-[backdrop-filter]:bg-background/85"
    >
      <div className="mx-auto flex max-w-7xl flex-col gap-3 px-4 py-3 sm:flex-row sm:items-center sm:justify-between lg:px-6">
        <div className="flex items-center gap-3">
          {resolvedBackHref ? (
            <Link
              href={resolvedBackHref}
              className={cn(
                buttonVariants({ variant: "outline", size: "sm" }),
                "gap-2",
              )}
            >
              <ArrowLeft className="size-4" aria-hidden />
              {resolvedBackLabel}
            </Link>
          ) : (
            <span className="text-xs text-muted-foreground">
              Step {currentMeta?.number ?? 1} of {WORKFLOW_STEPS.length}
            </span>
          )}
        </div>

        <div className="flex flex-col items-stretch gap-2 sm:flex-row sm:items-center sm:gap-3">
          {continueHint ? (
            <p className="text-xs text-muted-foreground">{continueHint}</p>
          ) : needsStream ? (
            <p className="text-xs text-muted-foreground">
              Select at least one process in Step 1 to continue.
            </p>
          ) : null}

          {onContinue ? (
            <Button
              type="button"
              size="sm"
              className="gap-2"
              disabled={effectiveDisabled}
              onClick={() => void onContinue()}
            >
              {continueBusy ? (
                <Loader2 className="size-4 animate-spin" aria-hidden />
              ) : null}
              {resolvedContinueLabel}
              {!continueBusy ? (
                <ArrowRight className="size-4" aria-hidden />
              ) : null}
            </Button>
          ) : resolvedContinueHref && !effectiveDisabled ? (
            <Link
              href={resolvedContinueHref}
              className={cn(buttonVariants({ size: "sm" }), "gap-2")}
            >
              {resolvedContinueLabel}
              <ArrowRight className="size-4" aria-hidden />
            </Link>
          ) : resolvedContinueHref ? (
            <Button type="button" size="sm" className="gap-2" disabled>
              {resolvedContinueLabel}
              <ArrowRight className="size-4" aria-hidden />
            </Button>
          ) : null}
        </div>
      </div>
    </footer>
  );
}
