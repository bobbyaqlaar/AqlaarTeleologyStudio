"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { Loader2, Plus, Sparkles } from "lucide-react";
import { agentService } from "@/lib/api/agent-service";
import { resolveEnterpriseFunctions } from "@/lib/constants/function-units";
import { notifyWizardProgressChanged } from "@/lib/constants/navigation";
import { NoBaselinesEmptyState } from "@/components/streams/no-baselines-empty-state";
import { StreamChipBar } from "@/components/streams/stream-chip-bar";
import { DenseSurfaceChrome } from "@/components/engagements/dense-surface";
import { WorkspaceLoadSwitch } from "@/components/engagements/workspace-load-switch";
import { StatusBanner } from "@/components/shared/status-banner";
import { teleologyService } from "@/lib/services/teleology-service";
import {
  runWorkspaceLoad,
  workspaceKindForPayload,
  type WorkspaceLoadKind,
} from "@/lib/api/workspace-load";
import { useRole } from "@/lib/context/role-context";
import type { StreamDisplayInfo } from "@/lib/process/current-flow-model";
import type {
  EnterpriseFunction,
  FunctionalUnit,
  TeleologyMatrix,
  TeleologyRow,
} from "@/lib/types";
import { TeleologyMatrixTable } from "@/components/teleology/teleology-matrix-table";
import { TeleologyRowEditor } from "@/components/teleology/teleology-row-editor";
import { Button } from "@/components/ui/button";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";

type BannerState = {
  variant: "info" | "success" | "warning" | "error";
  message: string;
} | null;

interface TeleologyWorkspaceProps {
  engagementId: string;
  loadedStreams: string[];
  streamDisplays?: StreamDisplayInfo[];
  enterpriseFunctions?: EnterpriseFunction[];
  functionUnits?: FunctionalUnit[];
}

function canStakeholderApproveRow(
  row: TeleologyRow,
  functionUnits: FunctionalUnit[],
): boolean {
  if (!row.functionUnit) {
    return true;
  }
  return functionUnits.includes(row.functionUnit as FunctionalUnit);
}

export function TeleologyWorkspace({
  engagementId,
  loadedStreams,
  streamDisplays,
  enterpriseFunctions,
  functionUnits: engagementFunctionUnits,
}: TeleologyWorkspaceProps): React.ReactNode {
  const { canEditAll, canEditUnit, canApprove, functionUnits } = useRole();
  const directory = resolveEnterpriseFunctions(
    enterpriseFunctions,
    engagementFunctionUnits,
  );
  const [matrix, setMatrix] = useState<TeleologyMatrix | null>(null);
  const [activeStream, setActiveStream] = useState<string>(
    loadedStreams[0] ?? "",
  );
  const [selectedRow, setSelectedRow] = useState<TeleologyRow | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadKind, setLoadKind] = useState<WorkspaceLoadKind>("ok");
  const [saving, setSaving] = useState(false);
  const [banner, setBanner] = useState<BannerState>(null);
  const [addFunctionUnit, setAddFunctionUnit] = useState<string>("");
  const [drafting, setDrafting] = useState(false);

  const displayById = useMemo(
    () => new Map((streamDisplays ?? []).map((item) => [item.id, item])),
    [streamDisplays],
  );
  const activeDisplay = displayById.get(activeStream) ?? null;

  const showBanner = (
    variant: BannerState extends null ? never : NonNullable<BannerState>["variant"],
    message: string,
  ): void => {
    setBanner({ variant, message });
  };

  const loadMatrix = useCallback(async (): Promise<void> => {
    setLoading(true);
    await runWorkspaceLoad(async () => {
      const data = await teleologyService.getMatrix(engagementId);
      setMatrix(data);
      setSelectedRow((current) => {
        if (!current) {
          return data.rows[0] ?? null;
        }
        return (
          data.rows.find((row) => row.id === current.id) ?? data.rows[0] ?? null
        );
      });
    }, setLoadKind);
    setLoading(false);
  }, [engagementId, setSelectedRow]);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      void loadMatrix();
    }, 0);
    return () => window.clearTimeout(timer);
  }, [loadMatrix]);

  useEffect(() => {
    if (!loadedStreams.includes(activeStream) && loadedStreams[0]) {
      const next = loadedStreams[0];
      const timer = window.setTimeout(() => {
        setActiveStream(next);
      }, 0);
      return () => window.clearTimeout(timer);
    }
    return undefined;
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
          .filter((unit): unit is string => Boolean(unit)),
      ),
    [streamRows],
  );

  const availableFunctionUnits = directory.filter(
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
    draft: Pick<
      TeleologyRow,
      "objectives" | "gaps" | "ambitions" | "orgAmbitions"
    >,
  ): Promise<void> => {
    if (!selectedRow || !selectedRowEditable) {
      return;
    }
    setSaving(true);
    setBanner(null);
    try {
      const updated = await teleologyService.updateRow(
        engagementId,
        selectedRow.id,
        draft,
      );
      refreshRow(updated);
      notifyWizardProgressChanged();
      showBanner("success", "Target outcomes saved.");
    } catch (error: unknown) {
      showBanner(
        "error",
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
    setBanner(null);
    try {
      const updated = await teleologyService.submitForReview(
        engagementId,
        selectedRow.id,
      );
      refreshRow(updated);
      notifyWizardProgressChanged();
      showBanner("success", "Submitted for stakeholder review.");
    } catch (error: unknown) {
      showBanner(
        "error",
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
    setBanner(null);
    try {
      const updated = await teleologyService.approveRow(
        engagementId,
        selectedRow.id,
      );
      refreshRow(updated);
      notifyWizardProgressChanged();
      showBanner("success", "Row approved.");
    } catch (error: unknown) {
      showBanner(
        "error",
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
    setBanner(null);
    try {
      const updated = await teleologyService.rejectRow(
        engagementId,
        selectedRow.id,
      );
      refreshRow(updated);
      showBanner("warning", "Row rejected — consultant can revise.");
    } catch (error: unknown) {
      showBanner(
        "error",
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
    setBanner(null);
    try {
      const updated = await teleologyService.setStatus(
        engagementId,
        selectedRow.id,
        "draft",
      );
      refreshRow(updated);
      showBanner("info", "Row reset to draft.");
    } catch (error: unknown) {
      showBanner(
        "error",
        error instanceof Error ? error.message : "Could not save.",
      );
    }
    setSaving(false);
  };

  const handleDraftWithAi = async (): Promise<void> => {
    if (!canEditAll || !activeStream) {
      return;
    }
    setDrafting(true);
    setBanner(null);
    try {
      const result = await agentService.draftTeleology(
        engagementId,
        activeStream,
      );
      await loadMatrix();
      notifyWizardProgressChanged();
      const touched = result.rows.filter(
        (row) => row.action !== "skipped_not_draft",
      ).length;
      const skipped = result.rows.length - touched;
      showBanner(
        "success",
        `AI drafted ${touched} row(s)` +
          (skipped > 0
            ? ` (${skipped} kept — already in review/approved)`
            : "") +
          " — review measures before submitting.",
      );
    } catch (error) {
      showBanner(
        "error",
        error instanceof Error
          ? `Drafting failed: ${error.message}`
          : "Drafting failed.",
      );
    }
    setDrafting(false);
  };

  const handleAddFunctionRow = async (): Promise<void> => {
    if (!addFunctionUnit || !canEditUnit(addFunctionUnit) || !activeStream) {
      return;
    }
    setSaving(true);
    setBanner(null);
    try {
      const created = await teleologyService.addFunctionRow(
        engagementId,
        activeStream,
        addFunctionUnit,
      );
      if (!created) {
        showBanner("error", "Could not save.");
        return;
      }
      await loadMatrix();
      setSelectedRow(created);
      notifyWizardProgressChanged();
      const label =
        directory.find((unit) => unit.id === addFunctionUnit)?.label ??
        addFunctionUnit;
      showBanner("success", `Added ${label} drill-down.`);
      setAddFunctionUnit("");
    } catch (error: unknown) {
      showBanner(
        "error",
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
        loadingMessage="Loading target outcomes…"
      />
    );
  }

  if (loadedStreams.length === 0) {
    return (
      <NoBaselinesEmptyState
        engagementId={engagementId}
        description="Include at least one process in Scope before capturing Target State."
      />
    );
  }

  return (
    <div className="mx-auto flex max-w-[1600px] flex-col gap-4">
      <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <StreamChipBar
          streams={loadedStreams}
          active={activeStream}
          streamDisplays={streamDisplays}
          onSelect={(streamType) => {
            setActiveStream(streamType);
            const nextRow = matrix.rows.find(
              (row) => row.streamType === streamType && !row.functionUnit,
            );
            setSelectedRow(nextRow ?? null);
          }}
        />
        <p className="text-xs text-muted-foreground">
          {streamRows.length} row{streamRows.length === 1 ? "" : "s"}
          {activeDisplay ? ` · ${activeDisplay.label}` : ""}
        </p>
      </div>

      {banner ? (
        <StatusBanner
          variant={banner.variant}
          message={banner.message}
          onDismiss={() => setBanner(null)}
        />
      ) : null}

      <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_420px]">
        <DenseSurfaceChrome
          header={
            <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
              <div>
                <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
                  Target outcomes
                </p>
                <p className="text-sm text-muted-foreground">
                  Measurable objectives for this process, with optional function
                  drill-downs.
                </p>
              </div>
              {canEditAll ||
              availableFunctionUnits.some((u) => canEditUnit(u.id)) ? (
                <div className="flex flex-wrap items-center gap-2">
                  {canEditAll ? (
                    <Button
                      size="sm"
                      variant="outline"
                      className="gap-1.5"
                      disabled={drafting || saving || !activeStream}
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
                  {availableFunctionUnits.filter((u) => canEditUnit(u.id))
                    .length > 0 ? (
                    <>
                      <Select
                        value={addFunctionUnit || null}
                        onValueChange={(value) =>
                          setAddFunctionUnit(value ?? "")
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
            streamDisplay={activeDisplay}
            enterpriseFunctions={enterpriseFunctions}
            functionUnits={engagementFunctionUnits}
          />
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
          streamDisplay={
            selectedRow
              ? (displayById.get(selectedRow.streamType) ?? activeDisplay)
              : activeDisplay
          }
          enterpriseFunctions={enterpriseFunctions}
          functionUnits={engagementFunctionUnits}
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
