"use client";

import Link from "next/link";
import { Target } from "lucide-react";
import type { FunctionalUnit, TeleologyRow, ValueStreamType } from "@/lib/types";
import { buttonVariants } from "@/components/ui/button";
import { cn } from "@/lib/utils";

interface ObjectivesContextPanelProps {
  engagementId: string;
  streamType: ValueStreamType;
  functionUnit?: FunctionalUnit | null;
  rows: TeleologyRow[];
  linkedGoalIds?: string[];
  classUri?: string | null;
  canLink?: boolean;
  onLinkGoal?: (rowId: string) => void;
}

/** Compact teleology context for Process / Ontology selection sidebars. */
export function ObjectivesContextPanel({
  engagementId,
  streamType,
  functionUnit,
  rows,
  linkedGoalIds = [],
  classUri,
  canLink = false,
  onLinkGoal,
}: ObjectivesContextPanelProps): React.ReactNode {
  const relevant = rows.filter(
    (row) =>
      row.streamType === streamType &&
      (row.functionUnit == null ||
        functionUnit == null ||
        row.functionUnit === functionUnit),
  );
  const linkedSet = new Set(linkedGoalIds);

  return (
    <div className="space-y-3 rounded-lg border border-border bg-card p-4">
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2 text-sm font-medium">
          <Target className="size-4 text-muted-foreground" />
          Objectives
        </div>
        <Link
          href={`/engagements/${engagementId}/reality`}
          className={cn(buttonVariants({ variant: "ghost", size: "sm" }))}
        >
          Compare
        </Link>
      </div>
      {relevant.length === 0 ? (
        <p className="text-xs text-muted-foreground">
          No teleology rows for this scope.{" "}
          <Link
            href={`/engagements/${engagementId}/teleology`}
            className="underline"
          >
            Capture goals
          </Link>
        </p>
      ) : (
        <ul className="space-y-2">
          {relevant.map((row) => {
            const preview =
              row.goals[0] || row.gaps[0] || row.ambitions[0] || "Empty row";
            const linked = linkedSet.has(row.id);
            return (
              <li
                key={row.id}
                className="rounded-md border border-border bg-muted/10 px-2.5 py-2 text-xs"
              >
                <p className="font-medium leading-snug">{preview}</p>
                <p className="mt-0.5 text-muted-foreground">
                  {row.functionUnit ?? "stream-wide"}
                  {linked ? " · linked" : ""}
                </p>
                {canLink && classUri && onLinkGoal && !linked ? (
                  <button
                    type="button"
                    className="mt-1.5 text-primary underline"
                    onClick={() => onLinkGoal(row.id)}
                  >
                    Link class to this goal
                  </button>
                ) : null}
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
