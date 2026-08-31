"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { ArrowRight, Loader2, Plus, Sparkles } from "lucide-react";
import { agentService } from "@/lib/api/agent-service";
import { FUNCTION_UNITS } from "@/lib/constants/function-units";
import { VALUE_STREAM_META, VALUE_STREAM_ORDER } from "@/lib/constants/value-streams";
import { NoBaselinesEmptyState } from "@/components/streams/no-baselines-empty-state";
import { StreamChipBar } from "@/components/streams/stream-chip-bar";
import { DenseSurfaceChrome } from "@/components/engagements/dense-surface";
import { WorkspaceLoadSwitch } from "@/components/engagements/workspace-load-switch";
import { teleologyService } from "@/lib/services/teleology-service";
import { runWorkspaceLoad, workspaceKindForPayload, type WorkspaceLoadKind } from "@/lib/api/workspace-load";
import { useRole } from "@/lib/context/role-context";
import type {
  FunctionalUnit,
  TeleologyMatrix,
  TeleologyRow,
  ValueStreamType,
} from "@/lib/types";
import { TeleologyMatrixTable } from "@/components/teleology/teleology-matrix-table";
import { TeleologyRowEditor } from "@/components/teleology/teleology-row-editor";
import { FunctionUnitLegend } from "@/components/functions/function-unit-legend";
import { Button, buttonVariants } from "@/components/ui/button";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { cn } from "@/lib/utils";

interface TeleologyWorkspaceProps {
  engagementId: string;
  loadedStreams: ValueStreamType[];
}

function canStakeholderApproveRow(
  row: TeleologyRow,
  functionUnits: FunctionalUnit[],
): boolean {
  if (!row.functionUnit) {
    return true;
  }
  return functionUnits.includes(row.functionUnit);
}

export function TeleologyWorkspace({
  engagementId,
  loadedStreams,
}: TeleologyWorkspaceProps): React.ReactNode {
  const { canEdit, canEditAll, canEditUnit, canApprove, functionUnits } =
    useRole();
  const [matrix, setMatrix] = useState<TeleologyMatrix | null>(null);
  const [activeStream, setActiveStream] = useState<ValueStreamType>(
    loadedStreams[0] ?? "o2c",
  );
  const [selectedRow, setSelectedRow] = useState<TeleologyRow | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadKind, setLoadKind] = useState<WorkspaceLoadKind>("ok");
  const [saving, setSaving] = useState(false);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [addFunctionUnit, setAddFunctionUnit] = useState<FunctionalUnit | "">(
    "",
  );
  const [drafting, setDrafting] = useState(false);

  const loadMatrix = useCallback(async (): Promise<void> => {
    setLoading(true);
    await runWorkspaceLoad(async () => {
      const data = await teleologyService.getMatrix(engagementId);
      setMatrix(data);
      setSelectedRow((current) => {
        if (!current) {
          return data.rows[0] ?? null;
        }
        return data.rows.find((row) => row.id === current.id) ?? data.rows[0] ?? null;
      });
    }, setLoadKind);
    setLoading(false);
  }, [engagementId]);

  useEffect(() => {
    void loadMatrix();
  }, [loadMatrix]);

  useEffect(() => {
    if (!loadedStreams.includes(activeStream) && loadedStreams[0]) {
      setActiveStream(loadedStreams[0]);
    }
  }, [activeStream, loadedStreams]);

  const streamRows = useMemo(() => {
    if (!matrix) {
      return [];
    }
    return matrix.rows.filter((row) => row.streamType === activeStream);
  }, [matrix, activeStream]);

  const existingFunctionUnits = useMemo(
    () =>
      new Set(
        streamRows
          .map((row) => row.functionUnit)
          .filter((unit): unit is FunctionalUnit => Boolean(unit)),
      ),
    [streamRows],
  );

  const availableFunctionUnits = FUNCTION_UNITS.filter(
    (unit) => !existingFunctionUnits.has(unit.id),
  );

  const refreshRow = (updated: TeleologyRow | null): void => {
    if (!updated || !matrix) {
      return;
    }
    setMatrix({
      ...matrix,
      rows: matrix.rows.map((row) => (row.id === updated.id ? updated : row)),
    });
    setSelectedRow(updated);
  };

  const selectedRowEditable =
    selectedRow != null && canEditUnit(selectedRow.functionUnit);

  const handleSave = async (
    draft: Pick<TeleologyRow, "goals" | "gaps" | "ambitions" | "orgAmbitions">,
  ): Promise<void> => {
    if (!selectedRow || !selectedRowEditable) {
      return;
    }
    setSaving(true);
    setStatusMessage(null);
    try {
      const updated = await teleologyService.updateRow(
        engagementId,
        selectedRow.id,
        draft,
      );
      refreshRow(updated);
      setStatusMessage("Teleology row saved.");
    } catch (error: unknown) {
      setStatusMessage(
        error instanceof Error ? error.message : "Could not save.",
      );
    }
    setSaving(false);
  };

  const handleSubmit = async (): Promise<void> => {
    if (!selectedRow || !selectedRowEditable) {
      return;
    }
    setSaving(true);
    setStatusMessage(null);
    try {
      const updated = await teleologyService.submitForReview(
        engagementId,
        selectedRow.id,
      );
      refreshRow(updated);
      setStatusMessage("Submitted for stakeholder review.");
    } catch (error: unknown) {
      setStatusMessage(
        error instanceof Error ? error.message : "Could not save.",
      );
    }
    setSaving(false);
  };

  const handleApprove = async (): Promise<void> => {
    if (!selectedRow || !canApprove) {
      return;
    }
    setSaving(true);
    setStatusMessage(null);
    try {
      const updated = await teleologyService.approveRow(
        engagementId,
        selectedRow.id,
      );
      refreshRow(updated);
      setStatusMessage("Row approved.");
    } catch (error: unknown) {
      setStatusMessage(
        error instanceof Error ? error.message : "Could not save.",
      );
    }
    setSaving(false);
  };

  const handleReject = async (): Promise<void> => {
    if (!selectedRow || !canApprove) {
      return;
    }
    setSaving(true);
    setStatusMessage(null);
    try {
      const updated = await teleologyService.rejectRow(
        engagementId,
        selectedRow.id,
      );
      refreshRow(updated);
      setStatusMessage("Row rejected — consultant can revise.");
    } catch (error: unknown) {
      setStatusMessage(
        error instanceof Error ? error.message : "Could not save.",
      );
    }
    setSaving(false);
  };

  const handleResetToDraft = async (): Promise<void> => {
    if (!selectedRow || !selectedRowEditable) {
      return;
    }
    setSaving(true);
    setStatusMessage(null);
    try {
      const updated = await teleologyService.setStatus(
        engagementId,
        selectedRow.id,
        "draft",
      );
      refreshRow(updated);
      setStatusMessage("Row reset to draft.");
    } catch (error: unknown) {
      setStatusMessage(
        error instanceof Error ? error.message : "Could not save.",
      );
    }
    setSaving(false);
  };

  const handleDraftWithAi = async (): Promise<void> => {
    if (!canEditAll) {
      return;
    }
    setDrafting(true);
    setStatusMessage(null);
    try {
      const result = await agentService.draftTeleology(
        engagementId,
        activeStream,
      );
      await loadMatrix();
      const touched = result.rows.filter(
        (row) => row.action !== "skipped_not_draft",
      ).length;
      const skipped = result.rows.length - touched;
      setStatusMessage(
        `AI drafted ${touched} row(s)` +
          (skipped > 0 ? ` (${skipped} kept — already in review/approved)` : "") +
          " — review and edit before submitting.",
      );
    } catch (error) {
      setStatusMessage(
        error instanceof Error
          ? `Drafting failed: ${error.message}`
          : "Drafting failed.",
      );
    }
    setDrafting(false);
  };

  const handleAddFunctionRow = async (): Promise<void> => {
    if (!addFunctionUnit || !canEditUnit(addFunctionUnit)) {
      return;
    }
    setSaving(true);
    setStatusMessage(null);
    try {
      const created = await teleologyService.addFunctionRow(
        engagementId,
        activeStream,
        addFunctionUnit,
      );
      if (!created) {
        setStatusMessage("Could not save.");
        return;
      }
      await loadMatrix();
      setSelectedRow(created);
      setStatusMessage(
        `Added ${FUNCTION_UNITS.find((u) => u.id === addFunctionUnit)?.label} drill-down.`,
      );
      setAddFunctionUnit("");
    } catch (error: unknown) {
      setStatusMessage(
        error instanceof Error ? error.message : "Could not save.",
      );
    }
    setSaving(false);
  };

  if (loading || loadKind !== "ok" || !matrix) {
    return (
      <WorkspaceLoadSwitch
        loading={loading}
        kind={workspaceKindForPayload(loadKind, matrix != null)}
        onRetry={() => void loadMatrix()}
        loadingMessage="Loading teleology matrix…"
      />
    );
  }

  if (loadedStreams.length === 0) {
    return (
      <NoBaselinesEmptyState
        engagementId={engagementId}
        description="Load at least one value stream before capturing teleology."
      />
    );
  }

  return (
    <div className="mx-auto flex max-w-[1600px] flex-col gap-4">
      <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <StreamChipBar
          streams={VALUE_STREAM_ORDER.filter((streamType) =>
            loadedStreams.includes(streamType),
          )}
          active={activeStream}
          onSelect={(streamType) => {
            setActiveStream(streamType);
            const nextRow = matrix.rows.find(
              (row) =>
                row.streamType === streamType && !row.functionUnit,
            );
            setSelectedRow(nextRow ?? null);
          }}
          order={VALUE_STREAM_ORDER}
        />
        <div className="flex items-center gap-3">
          <p className="text-xs text-muted-foreground">
            {streamRows.length} row{streamRows.length === 1 ? "" : "s"} ·{" "}
            {VALUE_STREAM_META[activeStream].label}
          </p>
          <Link
            href={`/engagements/${engagementId}/alignment`}
            className={cn(buttonVariants({ variant: "outline", size: "sm" }))}
          >
            View alignment
          </Link>
          <Link
            href={`/engagements/${engagementId}/review`}
            className={cn(buttonVariants({ size: "sm" }), "gap-2")}
          >
            Continue to review
            <ArrowRight className="size-4" />
          </Link>
        </div>
      </div>

      {statusMessage ? (
        <p className="text-sm text-muted-foreground">{statusMessage}</p>
      ) : null}

      <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_420px]">
        <DenseSurfaceChrome
          header={
            <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
              <div>
                <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
                  Teleology matrix
                </p>
                <p className="text-sm text-muted-foreground">
                  Stream row plus optional function drill-down per loaded baseline.
                </p>
              </div>
              {canEditAll || availableFunctionUnits.some((u) => canEditUnit(u.id)) ? (
                <div className="flex flex-wrap items-center gap-2">
                  {canEditAll ? (
                    <Button
                      size="sm"
                      variant="outline"
                      className="gap-1.5"
                      disabled={drafting || saving}
                      onClick={() => void handleDraftWithAi()}
                    >
                      {drafting ? (
                        <Loader2 className="size-4 animate-spin" />
                      ) : (
                        <Sparkles className="size-4" />
                      )}
                      Draft with AI
                    </Button>
                  ) : null}
                  {availableFunctionUnits.filter((u) => canEditUnit(u.id)).length >
                  0 ? (
                    <>
                      <Select
                        value={addFunctionUnit}
                        onValueChange={(value) =>
                          setAddFunctionUnit(value as FunctionalUnit)
                        }
                      >
                        <SelectTrigger className="w-[200px]" size="sm">
                          <SelectValue placeholder="Function drill-down" />
                        </SelectTrigger>
                        <SelectContent>
                          {availableFunctionUnits
                            .filter((unit) => canEditUnit(unit.id))
                            .map((unit) => (
                              <SelectItem key={unit.id} value={unit.id}>
                                {unit.label}
                              </SelectItem>
                            ))}
                        </SelectContent>
                      </Select>
                      <Button
                        size="sm"
                        variant="outline"
                        className="gap-1.5"
                        disabled={!addFunctionUnit || saving}
                        onClick={() => void handleAddFunctionRow()}
                      >
                        <Plus className="size-4" />
                        Add row
                      </Button>
                    </>
                  ) : null}
                </div>
              ) : null}
            </div>
          }
        >
          <TeleologyMatrixTable
            rows={streamRows}
            selectedRowId={selectedRow?.id ?? null}
            onSelect={setSelectedRow}
          />
          <FunctionUnitLegend compact />
        </DenseSurfaceChrome>

        <TeleologyRowEditor
          row={selectedRow}
          canEdit={selectedRowEditable}
          canApprove={canApprove}
          canApproveRow={
            selectedRow
              ? canStakeholderApproveRow(selectedRow, functionUnits)
              : false
          }
          saving={saving}
          onSave={(draft) => void handleSave(draft)}
          onSubmit={() => void handleSubmit()}
          onApprove={() => void handleApprove()}
          onReject={() => void handleReject()}
          onResetToDraft={() => void handleResetToDraft()}
        />
      </div>
    </div>
  );
}
