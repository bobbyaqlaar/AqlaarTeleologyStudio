"use client";

import { useEffect, useState } from "react";
import { Check, RotateCcw, Send, X } from "lucide-react";
import { resolveEnterpriseFunctions } from "@/lib/constants/function-units";
import type { StreamDisplayInfo } from "@/lib/process/current-flow-model";
import type {
  EnterpriseFunction,
  FunctionalUnit,
  OrgAmbitions,
  TeleologyObjective,
  TeleologyRow,
} from "@/lib/types";
import { ObjectivesEditor } from "@/components/teleology/objectives-editor";
import { OrgThemeSection } from "@/components/teleology/org-theme-section";
import { StringListField } from "@/components/teleology/string-list-field";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

interface TeleologyRowEditorProps {
  row: TeleologyRow | null;
  canEdit: boolean;
  canApprove: boolean;
  canApproveRow: boolean;
  saving: boolean;
  streamDisplay?: StreamDisplayInfo | null;
  enterpriseFunctions?: EnterpriseFunction[];
  functionUnits?: FunctionalUnit[];
  onSave: (
    draft: Pick<
      TeleologyRow,
      "objectives" | "gaps" | "ambitions" | "orgAmbitions"
    >,
  ) => void;
  onSubmit: () => void;
  onApprove: () => void;
  onReject: () => void;
  onResetToDraft: () => void;
}

function objectivesFromRow(row: TeleologyRow): TeleologyObjective[] {
  if (row.objectives && row.objectives.length > 0) {
    return row.objectives;
  }
  return (row.goals ?? []).map((statement, index) => ({
    id: `syn-${index}`,
    statement,
    kpi: "",
    currentValue: "",
    targetValue: "",
    horizon: "",
    ownerFunctionId: null,
  }));
}

export function TeleologyRowEditor({
  row,
  canEdit,
  canApprove,
  canApproveRow,
  saving,
  streamDisplay,
  enterpriseFunctions,
  functionUnits,
  onSave,
  onSubmit,
  onApprove,
  onReject,
  onResetToDraft,
}: TeleologyRowEditorProps): React.ReactNode {
  const directory = resolveEnterpriseFunctions(
    enterpriseFunctions,
    functionUnits,
  );
  const [objectives, setObjectives] = useState<TeleologyObjective[]>([]);
  const [gaps, setGaps] = useState<string[]>([]);
  const [ambitions, setAmbitions] = useState<string[]>([]);
  const [orgAmbitions, setOrgAmbitions] = useState<OrgAmbitions>({
    revenue: [],
    cost: [],
    cx: [],
    ttm: [],
  });

  useEffect(() => {
    if (!row) {
      return;
    }
    const timer = window.setTimeout(() => {
      setObjectives(objectivesFromRow(row));
      setGaps(row.gaps);
      setAmbitions(row.ambitions);
      setOrgAmbitions(row.orgAmbitions);
    }, 0);
    return () => window.clearTimeout(timer);
  }, [row]);

  if (!row) {
    return (
      <div className="rounded-lg border border-dashed border-border p-6 text-sm text-muted-foreground">
        Select a matrix row to edit target outcomes.
      </div>
    );
  }

  const functionMeta = row.functionUnit
    ? directory.find((fn) => fn.id === row.functionUnit)
    : null;
  const streamLabel =
    streamDisplay?.label ?? streamDisplay?.shortLabel ?? row.streamType;
  const streamShort =
    streamDisplay?.shortLabel ?? streamDisplay?.label ?? row.streamType;
  const readOnly = !canEdit || row.approvalStatus === "approved";

  return (
    <div className="space-y-5 rounded-lg border border-border bg-card p-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="text-xs uppercase tracking-wide text-muted-foreground">
            {functionMeta ? "Function drill-down" : "Process target state"}
          </p>
          <h3 className="mt-1 text-lg font-semibold">
            {functionMeta ? functionMeta.label : streamLabel}
          </h3>
          <p className="text-xs text-muted-foreground">
            {functionMeta
              ? `${streamShort} · scoped to ${functionMeta.label}`
              : `${streamShort} · process-wide outcomes`}
          </p>
        </div>
        <Badge className="capitalize">
          {row.approvalStatus.replace("_", " ")}
        </Badge>
      </div>

      <ObjectivesEditor
        objectives={objectives}
        enterpriseFunctions={directory}
        disabled={readOnly}
        onChange={setObjectives}
      />

      <StringListField
        id="gaps"
        label="Gaps"
        description="Current blockers preventing the target."
        items={gaps}
        disabled={readOnly}
        placeholder="Add gap…"
        onChange={setGaps}
      />

      <StringListField
        id="ambitions"
        label="Ambitions"
        description="Aspirational improvements beyond the committed targets."
        items={ambitions}
        disabled={readOnly}
        placeholder="Add ambition…"
        onChange={setAmbitions}
      />

      <OrgThemeSection
        orgAmbitions={orgAmbitions}
        disabled={readOnly}
        onChange={setOrgAmbitions}
      />

      <div className="flex flex-wrap gap-2 border-t border-border pt-4">
        {canEdit && row.approvalStatus !== "approved" ? (
          <>
            <Button
              size="sm"
              disabled={saving}
              onClick={() =>
                onSave({
                  objectives: objectives.filter((item) =>
                    item.statement.trim(),
                  ),
                  gaps,
                  ambitions,
                  orgAmbitions,
                })
              }
            >
              Save outcomes
            </Button>
            {(row.approvalStatus === "draft" ||
              row.approvalStatus === "rejected") && (
              <Button
                size="sm"
                variant="outline"
                className="gap-1.5"
                disabled={saving}
                onClick={onSubmit}
              >
                <Send className="size-3.5" />
                Submit for review
              </Button>
            )}
            {row.approvalStatus === "rejected" ? (
              <Button
                size="sm"
                variant="ghost"
                className="gap-1.5"
                disabled={saving}
                onClick={onResetToDraft}
              >
                <RotateCcw className="size-3.5" />
                Reset to draft
              </Button>
            ) : null}
          </>
        ) : null}

        {canApprove && row.approvalStatus === "in_review" && canApproveRow ? (
          <>
            <Button
              size="sm"
              className={cn("gap-1.5")}
              disabled={saving}
              onClick={onApprove}
            >
              <Check className="size-3.5" />
              Approve
            </Button>
            <Button
              size="sm"
              variant="destructive"
              className="gap-1.5"
              disabled={saving}
              onClick={onReject}
            >
              <X className="size-3.5" />
              Reject
            </Button>
          </>
        ) : null}

        {canApprove && row.approvalStatus === "in_review" && !canApproveRow ? (
          <p className="text-xs text-muted-foreground">
            Approval requires matching function scope for drill-down rows.
          </p>
        ) : null}
      </div>
    </div>
  );
}
