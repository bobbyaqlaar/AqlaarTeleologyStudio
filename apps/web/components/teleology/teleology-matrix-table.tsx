"use client";

import { ChevronRight } from "lucide-react";
import { resolveEnterpriseFunctions } from "@/lib/constants/function-units";
import { dotClassForToken } from "@/lib/constants/function-units";
import type { StreamDisplayInfo } from "@/lib/process/current-flow-model";
import type {
  EnterpriseFunction,
  FunctionalUnit,
  TeleologyRow,
} from "@/lib/types";
import { OrgThemeSummary } from "@/components/teleology/org-theme-section";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";

interface TeleologyMatrixTableProps {
  rows: TeleologyRow[];
  selectedRowId: string | null;
  onSelect: (row: TeleologyRow) => void;
  streamDisplay?: StreamDisplayInfo | null;
  enterpriseFunctions?: EnterpriseFunction[];
  functionUnits?: FunctionalUnit[];
}

const STATUS_VARIANT: Record<
  TeleologyRow["approvalStatus"],
  "default" | "secondary" | "outline" | "destructive"
> = {
  draft: "secondary",
  in_review: "outline",
  approved: "default",
  rejected: "destructive",
};

function objectiveCount(row: TeleologyRow): number {
  if (row.objectives && row.objectives.length > 0) {
    return row.objectives.length;
  }
  return row.goals.length;
}

export function TeleologyMatrixTable({
  rows,
  selectedRowId,
  onSelect,
  streamDisplay,
  enterpriseFunctions,
  functionUnits,
}: TeleologyMatrixTableProps): React.ReactNode {
  const directory = resolveEnterpriseFunctions(
    enterpriseFunctions,
    functionUnits,
  );
  const streamShort =
    streamDisplay?.shortLabel ?? streamDisplay?.label ?? "Process";
  const streamLabel = streamDisplay?.label ?? streamShort;

  if (rows.length === 0) {
    return (
      <div className="rounded-lg border border-dashed border-border p-6 text-sm text-muted-foreground">
        No target-state rows for this process yet. Outcomes appear when the
        process is in scope, or add a function drill-down.
      </div>
    );
  }

  return (
    <div className="overflow-hidden rounded-lg border border-border">
      <div className="overflow-x-auto">
        <table className="w-full min-w-[760px] text-left text-sm">
          <thead className="border-b border-border bg-muted/30 text-xs uppercase tracking-wide text-muted-foreground">
            <tr>
              <th className="px-3 py-2 font-medium">Scope</th>
              <th className="px-3 py-2 font-medium">Objectives</th>
              <th className="px-3 py-2 font-medium">Gaps</th>
              <th className="px-3 py-2 font-medium">Ambitions</th>
              <th className="px-3 py-2 font-medium">Business values</th>
              <th className="px-3 py-2 font-medium">Status</th>
              <th className="px-3 py-2 font-medium" aria-label="Select row" />
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => {
              const functionMeta = row.functionUnit
                ? directory.find((fn) => fn.id === row.functionUnit)
                : null;
              const selected = row.id === selectedRowId;

              return (
                <tr
                  key={row.id}
                  className={cn(
                    "cursor-pointer border-b border-border/70 transition-colors hover:bg-muted/20",
                    selected && "bg-primary/5",
                    row.functionUnit && "bg-muted/5",
                  )}
                  onClick={() => onSelect(row)}
                >
                  <td className="px-3 py-2.5">
                    <div className="flex items-center gap-2">
                      {row.functionUnit ? (
                        <span className="text-muted-foreground">↳</span>
                      ) : null}
                      <div>
                        <p className="font-medium">
                          {functionMeta ? functionMeta.label : streamShort}
                        </p>
                        <p className="text-xs text-muted-foreground">
                          {functionMeta
                            ? `${streamShort} · function drill-down`
                            : streamLabel}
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
                  <td className="px-3 py-2.5 text-muted-foreground">
                    {objectiveCount(row)}
                  </td>
                  <td className="px-3 py-2.5 text-muted-foreground">
                    {row.gaps.length}
                  </td>
                  <td className="px-3 py-2.5 text-muted-foreground">
                    {row.ambitions.length}
                  </td>
                  <td className="px-3 py-2.5">
                    <OrgThemeSummary orgAmbitions={row.orgAmbitions} />
                  </td>
                  <td className="px-3 py-2.5">
                    <Badge
                      variant={STATUS_VARIANT[row.approvalStatus]}
                      className="capitalize"
                    >
                      {row.approvalStatus.replace("_", " ")}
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
