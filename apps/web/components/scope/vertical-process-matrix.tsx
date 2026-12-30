"use client";

import { useState } from "react";
import { Check, Copy, Plus, Sparkles, Trash2 } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { VALUE_STREAM_META } from "@/lib/constants/value-streams";
import {
  activeProcessCount,
  copiedTemplateTag,
  orderedVerticalColumns,
  type CustomProcessRow,
  type MatrixProcessRow,
} from "@/lib/scope/step1-model";
import type { Industry, ValueStreamType } from "@/lib/types";
import { cn } from "@/lib/utils";

interface VerticalProcessMatrixProps {
  customerVertical: Industry;
  availableVerticals: Industry[];
  availableByVertical: Record<Industry, ValueStreamType[]>;
  verticalLabel: (vertical: Industry) => string;
  matrixRows: MatrixProcessRow[];
  customRows: CustomProcessRow[];
  canEdit: boolean;
  busy: boolean;
  onSwitchVertical: (
    nextVertical: Industry,
    mode: "replace-all" | "keep-copied",
  ) => void;
  onSelectCell: (familyType: ValueStreamType, vertical: Industry) => void;
  onToggleRow: (familyType: ValueStreamType) => void;
  onAddCustomProcess: (name: string) => void;
  onRenameCustomProcess: (type: string, label: string) => void;
  onRemoveCustomProcess: (type: string) => void;
}

/**
 * Step 1 Section A — Open Vertical × Process Matrix (Option B) + "+ Create from scratch".
 * - Customer vertical pinned in sticky Column 1.
 * - Max 1 template selected per process family row (radio semantics).
 * - Cross-vertical selections explicitly tagged "Copied template · from <Vertical>".
 * - Blank custom process takes name only (NO lead function, NO upfront participating functions).
 */
export function VerticalProcessMatrix({
  customerVertical,
  availableVerticals,
  availableByVertical,
  verticalLabel,
  matrixRows,
  customRows,
  canEdit,
  busy,
  onSwitchVertical,
  onSelectCell,
  onToggleRow,
  onAddCustomProcess,
  onRenameCustomProcess,
  onRemoveCustomProcess,
}: VerticalProcessMatrixProps): React.ReactNode {
  const [createOpen, setCreateOpen] = useState(false);
  const [newProcessName, setNewProcessName] = useState("");
  const [pendingVertical, setPendingVertical] = useState<Industry | null>(null);
  const [pendingDeleteCustom, setPendingDeleteCustom] =
    useState<CustomProcessRow | null>(null);

  const columns = orderedVerticalColumns(customerVertical, availableVerticals);
  const totalActive = activeProcessCount(matrixRows, customRows);
  const hasCopiedOverrides = matrixRows.some(
    (row) => row.enabled && row.origin === "copied",
  );

  const handleVerticalChange = (nextVertical: Industry): void => {
    if (nextVertical === customerVertical) {
      return;
    }
    if (hasCopiedOverrides) {
      setPendingVertical(nextVertical);
      return;
    }
    onSwitchVertical(nextVertical, "replace-all");
  };

  const handleCreateCustom = (): void => {
    const trimmed = newProcessName.trim();
    if (!trimmed) {
      return;
    }
    onAddCustomProcess(trimmed);
    setNewProcessName("");
    setCreateOpen(false);
  };

  return (
    <Card>
      <CardHeader className="gap-4 sm:flex-row sm:items-start sm:justify-between">
        <div className="space-y-1">
          <CardTitle className="font-heading text-xl font-medium">
            Process Scope — Vertical × Process Matrix
          </CardTitle>
          <CardDescription>
            Choose your customer vertical in Column 1 to auto-load its native
            process templates, pick at most one template per process family row,
            or add a blank custom process from scratch.
          </CardDescription>
        </div>

        <div className="flex shrink-0 flex-wrap items-end gap-3">
          <div className="min-w-52 space-y-1">
            <Label
              htmlFor="customer-vertical-select"
              className="text-xs font-medium text-muted-foreground"
            >
              Customer vertical (Column 1)
            </Label>
            <Select
              value={customerVertical}
              disabled={!canEdit || busy}
              onValueChange={(value) => handleVerticalChange(value as Industry)}
            >
              <SelectTrigger id="customer-vertical-select" className="w-full">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {columns.map((vertical) => (
                  <SelectItem key={vertical} value={vertical}>
                    {verticalLabel(vertical)}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>

          {canEdit ? (
            <Button
              type="button"
              variant="outline"
              size="sm"
              className="gap-1.5"
              disabled={busy}
              onClick={() => setCreateOpen(true)}
            >
              <Plus className="size-4" aria-hidden />
              Create from scratch
            </Button>
          ) : null}
        </div>
      </CardHeader>

      <CardContent className="space-y-6">
        {/* The first column's `min-w-64` is the second one's `left-64`: a table
            may shrink a cell that has only a width (PB-170). */}
        <div
          className="overflow-x-auto rounded-lg border border-border"
          data-slot="vertical-process-matrix"
        >
          <table className="w-full min-w-[720px] border-collapse text-sm">
            <thead>
              <tr className="border-b border-border bg-muted/30">
                <th
                  scope="col"
                  className="sticky left-0 z-20 w-64 min-w-64 border-r border-border bg-card px-4 py-3 text-left text-xs font-semibold uppercase tracking-wide text-muted-foreground"
                >
                  Process family
                </th>
                {columns.map((vertical, colIndex) => {
                  const isPinned = colIndex === 0;
                  return (
                    <th
                      key={vertical}
                      scope="col"
                      className={cn(
                        "min-w-44 border-r border-border px-3 py-3 text-left last:border-r-0",
                        isPinned &&
                          "sticky left-64 z-10 bg-wizard-pinned-surface",
                      )}
                    >
                      <div className="flex flex-col gap-1">
                        <span className="text-xs font-semibold text-foreground">
                          {verticalLabel(vertical)}
                        </span>
                        {isPinned ? (
                          <Badge
                            variant="default"
                            className="w-fit text-[10px] font-medium"
                          >
                            Customer vertical · Native
                          </Badge>
                        ) : (
                          <span className="text-[11px] font-normal text-muted-foreground">
                            Cross-vertical template
                          </span>
                        )}
                      </div>
                    </th>
                  );
                })}
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {matrixRows.map((row) => {
                const meta = VALUE_STREAM_META[row.familyType];
                const copiedTag = copiedTemplateTag(
                  row,
                  customerVertical,
                  verticalLabel,
                );
                const disableToggleOff = row.enabled && totalActive <= 1;

                return (
                  <tr
                    key={row.familyType}
                    data-row-family={row.familyType}
                    className={cn(!row.enabled && "opacity-60")}
                  >
                    <th
                      scope="row"
                      className="sticky left-0 z-20 w-64 min-w-64 border-r border-border bg-card px-4 py-3 text-left align-top font-normal"
                    >
                      <div className="space-y-1.5">
                        <div className="flex items-center justify-between gap-2">
                          <label className="flex cursor-pointer items-center gap-2 font-medium text-foreground">
                            <input
                              type="checkbox"
                              className="size-4 accent-primary"
                              checked={row.enabled}
                              disabled={!canEdit || busy || disableToggleOff}
                              aria-label={`Include ${meta.label}`}
                              onChange={() => onToggleRow(row.familyType)}
                            />
                            <span>
                              {meta.shortLabel} · {row.label}
                            </span>
                          </label>
                        </div>
                        <p className="text-xs text-muted-foreground">
                          {meta.description}
                        </p>
                        {copiedTag ? (
                          <span
                            data-slot="copied-template-tag"
                            className="inline-flex items-center gap-1.5 rounded-md border border-wizard-copied-border bg-wizard-copied-surface px-2 py-0.5 text-[11px] font-medium text-wizard-copied-foreground"
                          >
                            <Copy className="size-3" aria-hidden />
                            {copiedTag}
                          </span>
                        ) : row.enabled ? (
                          <span className="inline-flex items-center gap-1 text-[11px] text-muted-foreground">
                            <Sparkles className="size-3 text-primary" aria-hidden />
                            Native · {verticalLabel(customerVertical)}
                          </span>
                        ) : (
                          <span className="text-[11px] text-muted-foreground">
                            Excluded from scope
                          </span>
                        )}
                      </div>
                    </th>

                    {columns.map((vertical, colIndex) => {
                      const isPinned = colIndex === 0;
                      const supported = (
                        availableByVertical[vertical] ?? []
                      ).includes(row.familyType);
                      const isSelected =
                        row.enabled && row.selectedIndustry === vertical;
                      const isCopiedChoice = !isPinned && isSelected;

                      return (
                        <td
                          key={vertical}
                          className={cn(
                            "border-r border-border px-3 py-3 align-middle last:border-r-0",
                            isPinned &&
                              "sticky left-64 z-10 bg-wizard-pinned-surface",
                          )}
                        >
                          {supported ? (
                            <button
                              type="button"
                              role="radio"
                              aria-checked={isSelected}
                              aria-label={`${meta.label} from ${verticalLabel(vertical)}${!isPinned ? " (copied template)" : " (native)"}`}
                              disabled={!canEdit || busy}
                              onClick={() =>
                                onSelectCell(row.familyType, vertical)
                              }
                              className={cn(
                                "flex w-full items-center justify-between gap-2 rounded-lg border px-3 py-2 text-left text-xs transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                                isSelected &&
                                  !isCopiedChoice &&
                                  "border-primary bg-primary/10 font-medium text-foreground",
                                isCopiedChoice &&
                                  "border-wizard-copied-border bg-wizard-copied-surface font-medium text-wizard-copied-foreground",
                                !isSelected &&
                                  "border-border bg-background/70 text-muted-foreground hover:border-primary/40 hover:text-foreground",
                                (!canEdit || busy) &&
                                  "cursor-not-allowed opacity-70",
                              )}
                            >
                              <span className="truncate">
                                {isSelected
                                  ? isPinned
                                    ? "Native template"
                                    : "Copied template"
                                  : isPinned
                                    ? "Use native"
                                    : "Copy template"}
                              </span>
                              <span
                                className={cn(
                                  "flex size-4 shrink-0 items-center justify-center rounded-full border",
                                  isSelected
                                    ? "border-primary bg-primary text-primary-foreground"
                                    : "border-border bg-background",
                                )}
                                aria-hidden
                              >
                                {isSelected ? (
                                  <Check className="size-3" />
                                ) : null}
                              </span>
                            </button>
                          ) : (
                            <span className="block px-2 py-2 text-xs text-muted-foreground">
                              Unavailable
                            </span>
                          )}
                        </td>
                      );
                    })}
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>

        <section className="space-y-3" aria-label="Custom processes">
          <div className="flex flex-col gap-1 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <h3 className="text-sm font-semibold text-foreground">
                Custom processes ({customRows.length})
              </h3>
              <p className="text-xs text-muted-foreground">
                Blank processes start with name only. Participating functions are
                auto-derived from step tags in Step 2 (Current Flow).
              </p>
            </div>
          </div>

          {customRows.length === 0 ? (
            <div className="rounded-lg border border-dashed border-border bg-muted/15 px-4 py-3 text-xs text-muted-foreground">
              No custom processes yet. Use{" "}
              <span className="font-medium text-foreground">
                + Create from scratch
              </span>{" "}
              to add a client-specific process outside standard templates.
            </div>
          ) : (
            <div className="space-y-2">
              {customRows.map((custom) => {
                const disableDelete = totalActive <= 1;
                return (
                  <div
                    key={custom.type}
                    className="flex flex-col gap-2 rounded-lg border border-border bg-muted/15 px-3 py-2.5 sm:flex-row sm:items-center sm:justify-between"
                  >
                    <div className="flex min-w-0 flex-1 items-center gap-3">
                      <Badge variant="secondary" className="shrink-0">
                        Custom · Blank
                      </Badge>
                      <Input
                        value={custom.label}
                        disabled={!canEdit || busy}
                        aria-label={`Custom process name for ${custom.label}`}
                        onChange={(event) =>
                          onRenameCustomProcess(custom.type, event.target.value)
                        }
                        className="h-8 max-w-md"
                      />
                    </div>
                    {canEdit ? (
                      <Button
                        type="button"
                        variant="ghost"
                        size="sm"
                        className="gap-1.5 text-muted-foreground hover:text-destructive"
                        disabled={busy || disableDelete}
                        aria-label={`Remove custom process ${custom.label}`}
                        onClick={() => setPendingDeleteCustom(custom)}
                      >
                        <Trash2 className="size-4" aria-hidden />
                        Remove
                      </Button>
                    ) : null}
                  </div>
                );
              })}
            </div>
          )}
        </section>
      </CardContent>

      {/* "+ Create from scratch" modal — strictly name only (NO lead or participating functions). */}
      <Dialog open={createOpen} onOpenChange={setCreateOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Create blank process from scratch</DialogTitle>
            <DialogDescription>
              Name this custom process only. Participating enterprise functions
              will be derived automatically from step-level tags in Step 2.
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-2 py-2">
            <Label htmlFor="custom-process-name">Process name</Label>
            <Input
              id="custom-process-name"
              value={newProcessName}
              onChange={(event) => setNewProcessName(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter") {
                  event.preventDefault();
                  handleCreateCustom();
                }
              }}
              placeholder="e.g. Regulatory Filing to Approval"
            />
          </div>
          <DialogFooter>
            <Button
              type="button"
              variant="outline"
              onClick={() => setCreateOpen(false)}
            >
              Cancel
            </Button>
            <Button
              type="button"
              disabled={!newProcessName.trim()}
              onClick={handleCreateCustom}
            >
              Add blank process
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Confirm vertical switch when copied cross-vertical templates exist. */}
      <Dialog
        open={pendingVertical !== null}
        onOpenChange={(open) => {
          if (!open) {
            setPendingVertical(null);
          }
        }}
      >
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Switch customer vertical?</DialogTitle>
            <DialogDescription>
              You currently have copied templates from another vertical. Switching
              Column 1 to{" "}
              <span className="font-medium text-foreground">
                {pendingVertical ? verticalLabel(pendingVertical) : ""}
              </span>{" "}
              can either auto-load all native templates for that vertical or keep
              your copied template selections.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter className="gap-2 sm:justify-end">
            <Button
              type="button"
              variant="outline"
              onClick={() => setPendingVertical(null)}
            >
              Cancel
            </Button>
            <Button
              type="button"
              variant="secondary"
              onClick={() => {
                if (pendingVertical) {
                  onSwitchVertical(pendingVertical, "keep-copied");
                }
                setPendingVertical(null);
              }}
            >
              Switch & keep copied rows
            </Button>
            <Button
              type="button"
              onClick={() => {
                if (pendingVertical) {
                  onSwitchVertical(pendingVertical, "replace-all");
                }
                setPendingVertical(null);
              }}
            >
              Load all native templates
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Confirm custom process removal. */}
      <Dialog
        open={pendingDeleteCustom !== null}
        onOpenChange={(open) => {
          if (!open) {
            setPendingDeleteCustom(null);
          }
        }}
      >
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Remove custom process?</DialogTitle>
            <DialogDescription>
              Remove{" "}
              <span className="font-medium text-foreground">
                {pendingDeleteCustom?.label}
              </span>{" "}
              from engagement scope? Any unsaved references in this step will be
              dropped when you save.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button
              type="button"
              variant="outline"
              onClick={() => setPendingDeleteCustom(null)}
            >
              Cancel
            </Button>
            <Button
              type="button"
              variant="destructive"
              onClick={() => {
                if (pendingDeleteCustom) {
                  onRemoveCustomProcess(pendingDeleteCustom.type);
                }
                setPendingDeleteCustom(null);
              }}
            >
              Remove process
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </Card>
  );
}
