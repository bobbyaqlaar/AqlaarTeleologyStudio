"use client";

import { AlertTriangle, CheckCircle2, Users } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import type { ParticipatingFunctionsBreakdown } from "@/lib/process/current-flow-model";
import { cn } from "@/lib/utils";

interface ParticipatingFunctionsBarProps {
  breakdown: ParticipatingFunctionsBreakdown;
  onSelectFunction?: (functionId: string | "all") => void;
  activeFunction?: string | "all";
}

/**
 * Live auto-derived summary of Enterprise Functions participating in the
 * current process — computed strictly from step tags (no upfront declaration).
 * Explicitly distinguishes 0 steps, untagged steps, and participating functions.
 */
export function ParticipatingFunctionsBar({
  breakdown,
  onSelectFunction,
  activeFunction = "all",
}: ParticipatingFunctionsBarProps): React.ReactNode {
  const { totalSteps, taggedSteps, untaggedSteps, participating } = breakdown;

  return (
    <div
      data-slot="participating-functions-bar"
      className="flex flex-wrap items-center gap-2 rounded-lg border border-border bg-muted/30 px-3 py-2 text-xs"
    >
      <span className="inline-flex items-center gap-1.5 font-medium text-muted-foreground">
        <Users className="size-3.5" aria-hidden />
        Participating functions
      </span>

      {totalSteps === 0 ? (
        <span className="text-muted-foreground">
          No steps yet — derived automatically once steps are added and tagged.
        </span>
      ) : (
        <>
          {participating.length === 0 ? (
            <span className="text-muted-foreground">
              None derived yet — tag steps with an Enterprise Function.
            </span>
          ) : (
            <div className="flex flex-wrap items-center gap-1.5">
              {participating.map(({ fn, stepCount }) => {
                const interactive = Boolean(onSelectFunction);
                const isActive = activeFunction === fn.id;
                const content = (
                  <>
                    <span
                      className={cn("size-2 shrink-0 rounded-full", fn.dotClass)}
                      aria-hidden
                    />
                    <span className="font-medium text-foreground">
                      {fn.label}
                    </span>
                    <span className="text-muted-foreground">· {stepCount}</span>
                  </>
                );
                if (interactive) {
                  return (
                    <button
                      key={fn.id}
                      type="button"
                      onClick={() =>
                        onSelectFunction?.(isActive ? "all" : fn.id)
                      }
                      aria-pressed={isActive}
                      className={cn(
                        "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 transition-colors",
                        isActive
                          ? "border-primary bg-primary/10 text-foreground"
                          : "border-border bg-background hover:bg-muted/60",
                      )}
                    >
                      {content}
                    </button>
                  );
                }
                return (
                  <span
                    key={fn.id}
                    className="inline-flex items-center gap-1.5 rounded-full border border-border bg-background px-2.5 py-0.5"
                  >
                    {content}
                  </span>
                );
              })}
            </div>
          )}

          <span className="ml-auto flex items-center gap-1.5">
            {untaggedSteps > 0 ? (
              <Badge
                variant="outline"
                className="gap-1 border-status-warning-border bg-status-warning-surface text-status-warning-foreground"
              >
                <AlertTriangle className="size-3" aria-hidden />
                {untaggedSteps} untagged of {totalSteps}
              </Badge>
            ) : (
              <Badge
                variant="outline"
                className="gap-1 border-status-success-border bg-status-success-surface text-status-success-foreground"
              >
                <CheckCircle2 className="size-3" aria-hidden />
                All {taggedSteps} tagged
              </Badge>
            )}
          </span>
        </>
      )}
    </div>
  );
}
