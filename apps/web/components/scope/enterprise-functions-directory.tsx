"use client";

import { useState } from "react";
import { Building2, Lock, Plus, Trash2 } from "lucide-react";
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
  FUNCTION_UNIT_MAP,
  dotClassForToken,
} from "@/lib/constants/function-units";
import { canDeleteFunction } from "@/lib/scope/step1-model";
import type { EnterpriseFunction } from "@/lib/types";
import { cn } from "@/lib/utils";

interface EnterpriseFunctionsDirectoryProps {
  functions: EnterpriseFunction[];
  canEdit: boolean;
  busy: boolean;
  onRename: (id: string, nextLabel: string) => void;
  onAddCustom: (label: string) => void;
  onDelete: (id: string) => void;
}

/**
 * Step 1 Section B — Enterprise Functions Directory.
 * Map/rename standard functions to client terminology, add custom functions,
 * and delete unused functions (blocked with clear count when referenced).
 */
export function EnterpriseFunctionsDirectory({
  functions,
  canEdit,
  busy,
  onRename,
  onAddCustom,
  onDelete,
}: EnterpriseFunctionsDirectoryProps): React.ReactNode {
  const [newFunctionLabel, setNewFunctionLabel] = useState("");
  const [pendingDelete, setPendingDelete] = useState<EnterpriseFunction | null>(
    null,
  );

  const handleAdd = (): void => {
    const trimmed = newFunctionLabel.trim();
    if (!trimmed) {
      return;
    }
    onAddCustom(trimmed);
    setNewFunctionLabel("");
  };

  return (
    <Card id="enterprise-functions">
      <CardHeader className="gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div className="space-y-1">
          <CardTitle className="flex items-center gap-2 font-heading text-xl font-medium">
            <Building2 className="size-5 text-primary" aria-hidden />
            Enterprise Functions Directory
          </CardTitle>
          <CardDescription>
            Map standard functions to client terminology, add custom enterprise
            functions, and remove unused ones. Functions referenced in process
            steps or goals stay protected until unreferenced.
          </CardDescription>
        </div>
        <Badge variant="secondary" className="w-fit font-mono">
          {functions.length} active
        </Badge>
      </CardHeader>

      <CardContent className="space-y-4">
        <div className="divide-y divide-border rounded-lg border border-border">
          {functions.map((fn) => {
            const standardMeta = fn.standardId
              ? FUNCTION_UNIT_MAP[fn.standardId]
              : undefined;
            const deleteGuard = canDeleteFunction(fn, functions.length);
            const usage = fn.usageCount ?? 0;

            return (
              <div
                key={fn.id}
                data-function-id={fn.id}
                className="flex flex-col gap-3 px-4 py-3 sm:flex-row sm:items-center sm:justify-between"
              >
                <div className="flex min-w-0 flex-1 items-center gap-3">
                  <span
                    className={cn(
                      "size-3 shrink-0 rounded-full",
                      dotClassForToken(fn.token),
                    )}
                    aria-hidden
                  />
                  <div className="min-w-0 flex-1 space-y-1">
                    <Input
                      value={fn.label}
                      disabled={!canEdit || busy}
                      aria-label={`Client name for ${standardMeta?.label ?? fn.id}`}
                      onChange={(event) => onRename(fn.id, event.target.value)}
                      className="h-8 max-w-md"
                    />
                    <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
                      {fn.isCustom ? (
                        <Badge variant="outline" className="text-[10px]">
                          Custom function
                        </Badge>
                      ) : standardMeta ? (
                        <span>
                          Standard:{" "}
                          <span className="font-medium text-foreground/80">
                            {standardMeta.label}
                          </span>
                        </span>
                      ) : null}
                      {usage > 0 ? (
                        <span className="inline-flex items-center gap-1 font-mono text-[11px] text-foreground">
                          <Lock className="size-3 text-primary" aria-hidden />
                          In use ({usage})
                        </span>
                      ) : (
                        <span className="font-mono text-[11px]">Unused (0)</span>
                      )}
                    </div>
                  </div>
                </div>

                {canEdit ? (
                  <div className="flex shrink-0 items-center gap-2">
                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      disabled={busy || !deleteGuard.allowed}
                      title={deleteGuard.reason ?? `Delete ${fn.label}`}
                      aria-label={`Delete function ${fn.label}`}
                      onClick={() => setPendingDelete(fn)}
                      className="gap-1.5 text-muted-foreground hover:text-destructive"
                    >
                      <Trash2 className="size-4" aria-hidden />
                      Delete
                    </Button>
                  </div>
                ) : null}
              </div>
            );
          })}
        </div>

        {canEdit ? (
          <div className="flex flex-col gap-2 rounded-lg border border-dashed border-border bg-muted/15 p-3 sm:flex-row sm:items-end">
            <div className="flex-1 space-y-1">
              <Label
                htmlFor="new-custom-function-input"
                className="text-xs font-medium text-muted-foreground"
              >
                Add custom enterprise function
              </Label>
              <Input
                id="new-custom-function-input"
                value={newFunctionLabel}
                disabled={busy}
                onChange={(event) => setNewFunctionLabel(event.target.value)}
                onKeyDown={(event) => {
                  if (event.key === "Enter") {
                    event.preventDefault();
                    handleAdd();
                  }
                }}
                placeholder="e.g. Clinical Operations, Risk & Compliance"
                className="h-9"
              />
            </div>
            <Button
              type="button"
              variant="outline"
              size="sm"
              className="gap-1.5"
              disabled={busy || !newFunctionLabel.trim()}
              onClick={handleAdd}
            >
              <Plus className="size-4" aria-hidden />
              Add function
            </Button>
          </div>
        ) : null}
      </CardContent>

      <Dialog
        open={pendingDelete !== null}
        onOpenChange={(open) => {
          if (!open) {
            setPendingDelete(null);
          }
        }}
      >
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Delete unused enterprise function?</DialogTitle>
            <DialogDescription>
              Remove{" "}
              <span className="font-medium text-foreground">
                {pendingDelete?.label}
              </span>{" "}
              from this engagement&apos;s directory? This function currently has 0
              references.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button
              type="button"
              variant="outline"
              onClick={() => setPendingDelete(null)}
            >
              Cancel
            </Button>
            <Button
              type="button"
              variant="destructive"
              onClick={() => {
                if (pendingDelete) {
                  onDelete(pendingDelete.id);
                }
                setPendingDelete(null);
              }}
            >
              Delete function
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </Card>
  );
}
