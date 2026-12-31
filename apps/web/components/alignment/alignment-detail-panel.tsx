"use client";

import { Target, Workflow } from "lucide-react";
import {
  resolveEnterpriseFunctions,
  dotClassForToken,
} from "@/lib/constants/function-units";
import type { StreamDisplayInfo } from "@/lib/process/current-flow-model";
import type {
  AlignmentUnit,
  EnterpriseFunction,
  FunctionalUnit,
} from "@/lib/types";
import { ScoreBadge, scoreTone } from "@/components/alignment/score-badge";
import { feedbackScoreLabel } from "@/lib/alignment/feedback-label";
import { cn } from "@/lib/utils";

interface AlignmentDetailPanelProps {
  streamType: string;
  unit: AlignmentUnit | null;
  streamDisplay?: StreamDisplayInfo | null;
  enterpriseFunctions?: EnterpriseFunction[];
  functionUnits?: FunctionalUnit[];
}

const BREAKDOWN_ROWS: {
  key: keyof AlignmentUnit["scoreBreakdown"];
  label: string;
  max: number;
}[] = [
  { key: "goalsDefined", label: "Outcomes defined", max: 20 },
  { key: "processEvidence", label: "Process steps mapped", max: 20 },
  { key: "systemCoverage", label: "Applications on steps", max: 20 },
  { key: "ontologyCoverage", label: "Data model coverage", max: 20 },
  { key: "goalTraceability", label: "Concept → outcome links", max: 10 },
  { key: "feedbackClear", label: "Feedback resolved", max: 10 },
];

function ListBlock({
  title,
  items,
  emptyLabel,
  warning,
}: {
  title: string;
  items: string[];
  emptyLabel: string;
  warning?: boolean;
}): React.ReactNode {
  return (
    <div>
      <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
        {title}
      </p>
      {items.length === 0 ? (
        <p className="mt-1 text-sm text-muted-foreground">{emptyLabel}</p>
      ) : (
        <ul className="mt-1 space-y-1">
          {items.map((item) => (
            <li
              key={item}
              className={cn(
                "rounded-md border border-border bg-muted/10 px-2.5 py-1.5 text-sm",
                warning &&
                  "border-status-warning-border bg-status-warning-surface",
              )}
            >
              {item}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function barClassForRatio(value: number, max: number): string {
  const ratio = max <= 0 ? 0 : value / max;
  if (ratio >= 0.7) {
    return "bg-status-success-border";
  }
  if (ratio >= 0.4) {
    return "bg-status-warning-border";
  }
  return "bg-status-error-border";
}

export function AlignmentDetailPanel({
  streamType,
  unit,
  streamDisplay,
  enterpriseFunctions,
  functionUnits,
}: AlignmentDetailPanelProps): React.ReactNode {
  if (!unit) {
    return (
      <div className="rounded-lg border border-dashed border-border bg-card p-6 text-sm text-muted-foreground">
        Select a row to compare Reality against Target.
      </div>
    );
  }

  const directory = resolveEnterpriseFunctions(
    enterpriseFunctions,
    functionUnits,
  );
  const streamShort =
    streamDisplay?.shortLabel ?? streamDisplay?.label ?? streamType;
  const functionMeta = unit.functionUnit
    ? directory.find((fn) => fn.id === unit.functionUnit)
    : null;
  const ev = unit.evidence;
  const tone = scoreTone(unit.score);

  return (
    <div className="space-y-4 rounded-lg border border-border bg-card p-4">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="font-medium">
            {functionMeta
              ? functionMeta.label
              : `${streamShort} · process-wide`}
          </p>
          <p className="text-xs text-muted-foreground">
            Reality vs Target
          </p>
        </div>
        <div className={cn("rounded-lg px-3 py-1.5", tone.bg)}>
          <ScoreBadge score={unit.score} />
        </div>
      </div>

      <div className="space-y-1.5">
        <p className="text-xs text-muted-foreground">
          All six terms measure how much is captured, not whether it serves the
          stated purpose.
        </p>
        {BREAKDOWN_ROWS.map((row) => {
          const value = unit.scoreBreakdown[row.key];
          const noFeedback =
            row.key === "feedbackClear" && unit.evidence.commentCount === 0;
          const label = noFeedback
            ? feedbackScoreLabel(unit.evidence.commentCount)
            : row.label;
          return (
            <div key={row.key} className="flex items-center gap-2 text-xs">
              <span className="w-44 shrink-0 text-muted-foreground">
                {label}
              </span>
              <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-muted">
                <div
                  className={cn(
                    "h-full rounded-full",
                    barClassForRatio(value, row.max),
                  )}
                  style={{ width: `${(value / row.max) * 100}%` }}
                />
              </div>
              <span className="w-10 shrink-0 text-right tabular-nums text-muted-foreground">
                {noFeedback ? "none" : `${value}/${row.max}`}
              </span>
            </div>
          );
        })}
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <div className="space-y-3 rounded-lg border border-border/70 bg-muted/10 p-3">
          <div className="flex items-center gap-2 text-sm font-medium">
            <Workflow className="size-4 text-muted-foreground" />
            Reality (current)
          </div>
          <p className="text-xs text-muted-foreground">
            {ev.stepCount} process steps · {ev.stepsWithSystems} with applications ·{" "}
            {ev.ontologyClasses} concepts ({ev.bpmnLinkedClasses} step-linked,{" "}
            {ev.goalLinkedClasses} outcome-linked) ·{" "}
            {ev.commentCount === 0
              ? "no feedback filed"
              : `${ev.openComments} open of ${ev.commentCount} comments`}
          </p>
          {ev.systems.length > 0 ? (
            <p className="text-xs text-muted-foreground">
              Applications: {ev.systems.join(", ")}
            </p>
          ) : null}
          {ev.stepNames.length > 0 ? (
            <ul className="space-y-1">
              {ev.stepNames.map((name) => (
                <li
                  key={name}
                  className="rounded-md border border-border bg-card px-2.5 py-1 text-xs"
                >
                  {name}
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-sm text-muted-foreground">
              No process steps mapped yet.
            </p>
          )}
        </div>

        <div className="space-y-3 rounded-lg border border-primary/20 bg-primary/[0.03] p-3">
          <div className="flex items-center gap-2 text-sm font-medium">
            <Target className="size-4 text-primary" />
            Target
          </div>
          {functionMeta ? (
            <p className="flex items-center gap-1.5 text-xs text-muted-foreground">
              <span
                className={cn(
                  "size-1.5 rounded-full",
                  dotClassForToken(functionMeta.token),
                )}
                aria-hidden
              />
              {functionMeta.label}
            </p>
          ) : null}
          <ListBlock
            title="Objectives"
            items={unit.goals}
            emptyLabel="No target outcomes captured yet."
          />
          <ListBlock
            title="Stated gaps"
            items={unit.gaps}
            emptyLabel="No gaps captured."
            warning
          />
          <ListBlock
            title="Ambitions"
            items={unit.ambitions}
            emptyLabel="No ambitions captured."
          />
        </div>
      </div>
    </div>
  );
}
