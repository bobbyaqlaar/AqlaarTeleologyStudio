"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Loader2, Plus, Sparkles } from "lucide-react";
import { agentService } from "@/lib/api/agent-service";
import { resolveEnterpriseFunctions } from "@/lib/constants/function-units";
import { notifyWizardProgressChanged } from "@/lib/constants/navigation";
import { NoBaselinesEmptyState } from "@/components/streams/no-baselines-empty-state";
import { StreamChipBar } from "@/components/streams/stream-chip-bar";
import { DenseSurfaceChrome } from "@/components/engagements/dense-surface";
import { WorkspaceLoadSwitch } from "@/components/engagements/workspace-load-switch";
import { StatusBanner } from "@/components/shared/status-banner";
import { useSaveOnLeave } from "@/lib/navigation/use-save-on-leave";
import { teleologyService } from "@/lib/services/teleology-service";
import {
  fieldsFromRow,
  fieldsToSave,
  openRow,
  unsavedFields,
  type OutcomeFields,
} from "@/lib/teleology/open-row";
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

/** Where the page answers: at its top, or under the editor's buttons. */
type BannerPlace = "top" | "buttons";

type BannerState = {
  variant: "info" | "success" | "warning" | "error";
  message: string;
  place: BannerPlace;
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
  functionUnits: readonly string[],
): boolean {
  if (!row.functionUnit) {
    return true;
  }
  return functionUnits.includes(row.functionUnit);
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
  const [pickedRowId, setPickedRowId] = useState<string | null>(null);
  // Unsaved edits, with the row they were made on: once that row is replaced
  // or another is open, they no longer apply.
  const [edits, setEdits] = useState<{
    row: TeleologyRow;
    fields: OutcomeFields;
  } | null>(null);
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
    place: BannerPlace = "top",
  ): void => {
    setBanner({ variant, message, place });
  };

  /** Replaces the rows without unmounting the page. */
  const reloadMatrix = useCallback(async (): Promise<void> => {
    await runWorkspaceLoad(async () => {
      setMatrix(await teleologyService.getMatrix(engagementId));
    }, setLoadKind);
  }, [engagementId]);

  const loadMatrix = useCallback(async (): Promise<void> => {
    setLoading(true);
    await reloadMatrix();
    setLoading(false);
  }, [reloadMatrix]);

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

  const selectedRow = openRow(streamRows, pickedRowId);
  const fields =
    selectedRow && edits?.row === selectedRow
      ? edits.fields
      : selectedRow && fieldsFromRow(selectedRow);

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
  };

  const edited = edits && matrix?.rows.includes(edits.row) ? edits : null;
  const unsaved = edited && unsavedFields(edited.row, edited.fields);

  /**
   * Saves what is typed and not saved, on the row it was typed on, before an
   * action replaces that row. Returns the banner's opening words. Throws if
   * the save fails; the caller must then not act, and says what is `undone`.
   */
  const saveEdits = async (undone: string): Promise<string> => {
    if (!edited || !unsaved) {
      return "";
    }
    try {
      refreshRow(
        await teleologyService.updateRow(engagementId, edited.row.id, unsaved),
      );
    } catch (error: unknown) {
      throw new Error(
        `Your changes could not be saved, so ${undone}` +
          (error instanceof Error ? `: ${error.message}` : "."),
      );
    }
    notifyWizardProgressChanged();
    return "Your changes were saved. ";
  };

  /** Runs `action` with the edits saved first and the page locked. */
  const saveThen = async (
    undone: string,
    action: (saved: string) => Promise<void>,
    place: BannerPlace = "top",
  ): Promise<void> => {
    setSaving(true);
    setBanner(null);
    let saved = "";
    try {
      saved = await saveEdits(undone);
      await action(saved);
    } catch (error: unknown) {
      showBanner(
        "error",
        saved + (error instanceof Error ? error.message : "Could not save."),
        place,
      );
    }
    setSaving(false);
  };

  useSaveOnLeave({
    unsaved: unsaved != null,
    busy: saving || drafting,
    saveThen: (open) => saveThen("this page stays open", async () => open()),
    save: () => saveEdits("the page was left"),
  });

  // Under the buttons it can be just off the screen; at the top, far off it.
  const bannerRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (banner?.place === "buttons" || banner?.variant === "error") {
      bannerRef.current?.scrollIntoView({ block: "nearest" });
    }
  }, [banner]);

  const selectedRowEditable =
    selectedRow != null && canEditUnit(selectedRow.functionUnit);

  const handleSave = async (): Promise<void> => {
    if (!selectedRow || !fields || !selectedRowEditable) {
      return;
    }
    setSaving(true);
    setBanner(null);
    try {
      const updated = await teleologyService.updateRow(
        engagementId,
        selectedRow.id,
        fieldsToSave(fields),
      );
      refreshRow(updated);
      notifyWizardProgressChanged();
      showBanner("success", "Target outcomes saved.", "buttons");
    } catch (error: unknown) {
      showBanner(
        "error",
        error instanceof Error ? error.message : "Could not save.",
        "buttons",
      );
    }
    setSaving(false);
  };

  const changeStatus = async (
    undone: string,
    change: (engagementId: string, rowId: string) => Promise<TeleologyRow | null>,
    done: Omit<NonNullable<BannerState>, "place">,
  ): Promise<void> => {
    if (!selectedRow) {
      return;
    }
    await saveThen(
      undone,
      async (saved) => {
        refreshRow(await change(engagementId, selectedRow.id));
        notifyWizardProgressChanged();
        showBanner(done.variant, saved + done.message, "buttons");
      },
      "buttons",
    );
  };

  const handleSubmit = async (): Promise<void> => {
    if (selectedRowEditable) {
      await changeStatus(
        "nothing was submitted",
        teleologyService.submitForReview,
        { variant: "success", message: "Submitted for stakeholder review." },
      );
    }
  };

  const handleApprove = async (): Promise<void> => {
    if (canApprove) {
      await changeStatus("nothing was approved", teleologyService.approveRow, {
        variant: "success",
        message: "Row approved.",
      });
    }
  };

  const handleReject = async (): Promise<void> => {
    if (canApprove) {
      await changeStatus("nothing was rejected", teleologyService.rejectRow, {
        variant: "warning",
        message: "Row rejected — consultant can revise.",
      });
    }
  };

  const handleResetToDraft = async (): Promise<void> => {
    if (selectedRowEditable) {
      await changeStatus(
        "nothing was reset",
        (id, rowId) => teleologyService.setStatus(id, rowId, "draft"),
        { variant: "info", message: "Row reset to draft." },
      );
    }
  };

  /** Opens another row or stream, once what is typed on this one is saved. */
  const moveTo = async (stream: string, rowId: string | null): Promise<void> => {
    if (saving) {
      return;
    }
    await saveThen("this row stays open", async (saved) => {
      setActiveStream(stream);
      setPickedRowId(rowId);
      if (saved) {
        showBanner("success", saved.trim());
      }
    });
  };

  const handleDraftWithAi = async (): Promise<void> => {
    if (!canEditAll || !activeStream) {
      return;
    }
    setDrafting(true);
    setBanner(null);
    let saved = "";
    try {
      saved = await saveEdits("nothing was drafted");
    } catch (error: unknown) {
      showBanner("error", error instanceof Error ? error.message : "");
      setDrafting(false);
      return;
    }
    try {
      const result = await agentService.draftTeleology(
        engagementId,
        activeStream,
      );
      await reloadMatrix();
      notifyWizardProgressChanged();
      const touched = result.rows.filter(
        (row) => row.action !== "skipped_not_draft",
      ).length;
      const skipped = result.rows.length - touched;
      showBanner(
        "success",
        `${saved}AI drafted ${touched} row(s)` +
          (skipped > 0
            ? ` (${skipped} kept — already in review/approved)`
            : "") +
          " — review measures before submitting.",
      );
    } catch (error) {
      showBanner(
        "error",
        error instanceof Error
          ? `${saved}Drafting failed: ${error.message}`
          : `${saved}Drafting failed.`,
      );
    }
    setDrafting(false);
  };

  const handleAddFunctionRow = async (): Promise<void> => {
    if (!addFunctionUnit || !canEditUnit(addFunctionUnit) || !activeStream) {
      return;
    }
    await saveThen("no row was added", async (saved) => {
      const created = await teleologyService.addFunctionRow(
        engagementId,
        activeStream,
        addFunctionUnit,
      );
      if (!created) {
        throw new Error("Could not save.");
      }
      await reloadMatrix();
      setPickedRowId(created.id);
      notifyWizardProgressChanged();
      const label =
        directory.find((unit) => unit.id === addFunctionUnit)?.label ??
        addFunctionUnit;
      showBanner("success", `${saved}Added ${label} drill-down.`);
      setAddFunctionUnit("");
    });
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

  const message = banner ? (
    <div ref={bannerRef}>
      <StatusBanner
        variant={banner.variant}
        message={banner.message}
        onDismiss={() => setBanner(null)}
      />
    </div>
  ) : null;

  return (
    <div className="mx-auto flex max-w-[1600px] flex-col gap-4">
      <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <StreamChipBar
          streams={loadedStreams}
          active={activeStream}
          streamDisplays={streamDisplays}
          onSelect={(streamType) => void moveTo(streamType, null)}
        />
        <p className="text-xs text-muted-foreground">
          {streamRows.length} row{streamRows.length === 1 ? "" : "s"}
          {activeDisplay ? ` · ${activeDisplay.label}` : ""}
        </p>
      </div>

      {banner?.place === "top" ? message : null}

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
                        disabled={!addFunctionUnit || saving || drafting}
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
            onSelect={(row) => void moveTo(row.streamType, row.id)}
            streamDisplay={activeDisplay}
            enterpriseFunctions={enterpriseFunctions}
            functionUnits={engagementFunctionUnits}
          />
        </DenseSurfaceChrome>

        <TeleologyRowEditor
          row={selectedRow}
          fields={fields}
          onFieldsChange={(next) =>
            selectedRow && setEdits({ row: selectedRow, fields: next })
          }
          canEdit={selectedRowEditable}
          canApprove={canApprove}
          canApproveRow={
            selectedRow
              ? canStakeholderApproveRow(selectedRow, functionUnits)
              : false
          }
          saving={saving || drafting}
          message={banner?.place === "buttons" ? message : null}
          streamDisplay={
            selectedRow
              ? (displayById.get(selectedRow.streamType) ?? activeDisplay)
              : activeDisplay
          }
          enterpriseFunctions={enterpriseFunctions}
          functionUnits={engagementFunctionUnits}
          onSave={() => void handleSave()}
          onSubmit={() => void handleSubmit()}
          onApprove={() => void handleApprove()}
          onReject={() => void handleReject()}
          onResetToDraft={() => void handleResetToDraft()}
        />
      </div>
    </div>
  );
}
