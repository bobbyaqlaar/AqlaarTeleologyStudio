"use client";

import { Check, RotateCcw, Send, X } from "lucide-react";
import { resolveEnterpriseFunctions } from "@/lib/constants/function-units";
import type { OutcomeFields } from "@/lib/teleology/open-row";
import type { StreamDisplayInfo } from "@/lib/process/current-flow-model";
import type {
  EnterpriseFunction,
  FunctionalUnit,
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
  fields: OutcomeFields | null;
  onFieldsChange: (fields: OutcomeFields) => void;
  canEdit: boolean;
  canApprove: boolean;
  canApproveRow: boolean;
  /** Read-only for now: the answer to a save or a draft replaces the row. */
  saving: boolean;
  streamDisplay?: StreamDisplayInfo | null;
  enterpriseFunctions?: EnterpriseFunction[];
  functionUnits?: FunctionalUnit[];
  /** The answer to the last button clicked here. */
  message: React.ReactNode;
  onSave: () => void;
  onSubmit: () => void;
  onApprove: () => void;
  onReject: () => void;
  onResetToDraft: () => void;
}

export function TeleologyRowEditor({
  row,
  fields,
  onFieldsChange,
  canEdit,
  canApprove,
  canApproveRow,
  saving,
  streamDisplay,
  enterpriseFunctions,
  functionUnits,
  message,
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

  if (!row || !fields) {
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
  const readOnly = saving || !canEdit || row.approvalStatus === "approved";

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
        objectives={fields.objectives}
        enterpriseFunctions={directory}
        disabled={readOnly}
        onChange={(objectives) => onFieldsChange({ ...fields, objectives })}
      />

      <StringListField
        id="gaps"
        label="Gaps"
        description="Current blockers preventing the target."
        items={fields.gaps}
        disabled={readOnly}
        placeholder="Add gap…"
        onChange={(gaps) => onFieldsChange({ ...fields, gaps })}
      />

      <StringListField
        id="ambitions"
        label="Ambitions"
        description="Aspirational improvements beyond the committed targets."
        items={fields.ambitions}
        disabled={readOnly}
        placeholder="Add ambition…"
        onChange={(ambitions) => onFieldsChange({ ...fields, ambitions })}
      />

      <OrgThemeSection
        orgAmbitions={fields.orgAmbitions}
        disabled={readOnly}
        onChange={(orgAmbitions) =>
          onFieldsChange({ ...fields, orgAmbitions })
        }
      />

      <div className="flex flex-wrap gap-2 border-t border-border pt-4">
        {canEdit && row.approvalStatus !== "approved" ? (
          <>
            <Button
              size="sm"
              disabled={saving}
              onClick={onSave}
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
      {message}
    </div>
  );
}
