"use client";

import { ChevronRight } from "lucide-react";
import {
  resolveEnterpriseFunctions,
  dotClassForToken,
} from "@/lib/constants/function-units";
import { ORG_THEMES } from "@/lib/constants/org-themes";
import type { StreamDisplayInfo } from "@/lib/process/current-flow-model";
import type {
  AlignmentStream,
  AlignmentUnit,
  EnterpriseFunction,
  FunctionalUnit,
} from "@/lib/types";
import { Badge } from "@/components/ui/badge";
import { ScoreBadge } from "@/components/alignment/score-badge";
import { cn } from "@/lib/utils";

const INTERNAL = ORG_THEMES.filter((theme) => theme.internal);

const STATUS_VARIANT: Record<
  string,
  "default" | "secondary" | "outline" | "destructive"
> = {
  draft: "secondary",
  in_review: "outline",
  approved: "default",
  rejected: "destructive",
};

interface AlignmentHeatmapProps {
  stream: AlignmentStream;
  selectedUnit: AlignmentUnit | null;
  onSelect: (unit: AlignmentUnit) => void;
  streamDisplay?: StreamDisplayInfo | null;
  enterpriseFunctions?: EnterpriseFunction[];
  functionUnits?: FunctionalUnit[];
}

function themeCell(count: number): React.ReactNode {
  if (count === 0) {
    return (
      <span className="inline-flex size-6 items-center justify-center rounded-md bg-muted/40 text-xs text-muted-foreground">
        –
      </span>
    );
  }
  return (
    <span
      className={cn(
        "inline-flex size-6 items-center justify-center rounded-md text-xs font-medium tabular-nums",
        count >= 2
          ? "bg-primary/20 text-primary"
          : "bg-primary/10 text-primary/80",
      )}
    >
      {count}
    </span>
  );
}

export function AlignmentHeatmap({
  stream,
  selectedUnit,
  onSelect,
  streamDisplay,
  enterpriseFunctions,
  functionUnits,
}: AlignmentHeatmapProps): React.ReactNode {
  const directory = resolveEnterpriseFunctions(
    enterpriseFunctions,
    functionUnits,
  );
  const streamShort =
    streamDisplay?.shortLabel ?? streamDisplay?.label ?? stream.streamType;

  return (
    <div className="overflow-hidden rounded-lg border border-border">
      <div className="overflow-x-auto">
        <table className="w-full min-w-[1000px] text-left text-sm">
          <thead className="border-b border-border bg-muted/30 text-xs uppercase tracking-wide text-muted-foreground">
            <tr>
              {["Scope", "Capture completeness", "Target", "Reality"].map(
                (name) => (
                  <th key={name} rowSpan={2} className="px-3 py-2 font-medium">
                    {name}
                  </th>
                ),
              )}
              {ORG_THEMES.filter((theme) => !theme.internal).map((theme) => (
                <th
                  key={theme.id}
                  rowSpan={2}
                  title={theme.label}
                  className="px-2 py-2 text-center font-medium"
                >
                  {theme.shortLabel}
                </th>
              ))}
              <th
                colSpan={INTERNAL.length}
                scope="colgroup"
                className="px-2 pt-2 text-center font-medium"
              >
                Internal
              </th>
              <th rowSpan={2} className="px-3 py-2 font-medium">
                Status
              </th>
              <th
                rowSpan={2}
                className="px-3 py-2 font-medium"
                aria-label="Select row"
              />
            </tr>
            <tr>
              {INTERNAL.map((theme) => (
                <th
                  key={theme.id}
                  title={theme.label}
                  className="px-2 pb-2 text-center font-medium"
                >
                  {/* "Internal" is the heading above. */}
                  {theme.shortLabel.replace("Internal - ", "")}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {stream.units.map((unit) => {
              const functionMeta = unit.functionUnit
                ? directory.find((fn) => fn.id === unit.functionUnit)
                : null;
              const selected =
                selectedUnit?.functionUnit === unit.functionUnit;
              const ev = unit.evidence;

              return (
                <tr
                  key={unit.functionUnit ?? "__stream__"}
                  className={cn(
                    "cursor-pointer border-b border-border/70 transition-colors hover:bg-muted/20",
                    selected && "bg-primary/5",
                    unit.functionUnit && "bg-muted/5",
                  )}
                  onClick={() => onSelect(unit)}
                >
                  <td className="px-3 py-2.5">
                    <div className="flex items-center gap-2">
                      {unit.functionUnit ? (
                        <span className="text-muted-foreground">↳</span>
                      ) : null}
                      <div>
                        <p className="font-medium">
                          {functionMeta ? functionMeta.label : streamShort}
                        </p>
                        <p className="text-xs text-muted-foreground">
                          {functionMeta
                            ? "function drill-down"
                            : "process-wide"}
                        </p>
                      </div>
                      {functionMeta ? (
                        <span
                          className={cn(
                            "size-2 shrink-0 rounded-full",
                            dotClassForToken(functionMeta.token),
                          )}
                          aria-hidden
                        />
                      ) : null}
                    </div>
                  </td>
                  <td className="px-3 py-2.5">
                    <ScoreBadge score={unit.score} />
                  </td>
                  <td className="px-3 py-2.5 text-xs text-muted-foreground">
                    {unit.goals.length} objectives · {unit.ambitions.length}{" "}
                    ambitions
                    {unit.gaps.length > 0 ? (
                      <span className="ml-1 text-status-warning-foreground">
                        · {unit.gaps.length} gaps
                      </span>
                    ) : null}
                  </td>
                  <td className="px-3 py-2.5 text-xs text-muted-foreground">
                    {ev.stepCount} steps · {ev.stepsWithSystems} with applications ·{" "}
                    {ev.ontologyClasses} concepts
                    {ev.openComments > 0 ? (
                      <span className="ml-1 text-status-warning-foreground">
                        · {ev.openComments} open comments
                      </span>
                    ) : null}
                  </td>
                  {ORG_THEMES.map((theme) => (
                    <td key={theme.id} className="px-2 py-2.5 text-center">
                      {themeCell(unit.orgAmbitions[theme.id]?.length ?? 0)}
                    </td>
                  ))}
                  <td className="px-3 py-2.5">
                    <Badge
                      variant={
                        STATUS_VARIANT[unit.approvalStatus] ?? "secondary"
                      }
                      className="capitalize"
                    >
                      {unit.approvalStatus.replace("_", " ")}
                    </Badge>
                  </td>
                  <td className="px-3 py-2.5 text-muted-foreground">
                    <ChevronRight className="size-4" />
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
