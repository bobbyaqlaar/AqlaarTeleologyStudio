"use client";

import { useEffect, useRef, useState } from "react";
import { Plus } from "lucide-react";
import { NamedStateFrame } from "@/components/engagements/named-state-frame";
import { WorkspaceLoadSwitch } from "@/components/engagements/workspace-load-switch";
import { ApplicationDialog } from "@/components/inventory/application-dialog";
import { RemoveDialog } from "@/components/shared/remove-dialog";
import { StatusBanner } from "@/components/shared/status-banner";
import { Button } from "@/components/ui/button";
import { resolveEnterpriseFunctions } from "@/lib/constants/function-units";
import { useRole } from "@/lib/context/role-context";
import {
  ageText,
  changedFacts,
  localDay,
  originText,
  ownerText,
} from "@/lib/inventory/inventory";
import { useInventory } from "@/lib/inventory/use-inventory";
import { writeFailure } from "@/lib/people/write-failure";
import { inventoryService } from "@/lib/services/inventory-service";
import type { Application, Engagement } from "@/lib/types";

type OpenDialog =
  | { kind: "add" }
  | { kind: "edit"; application: Application }
  | { kind: "remove"; application: Application };

interface Notice {
  variant: "success" | "warning";
  message: string;
}

/** What the client runs. Consultants keep the list; every member reads it. */
export function ApplicationsWorkspace({
  engagement,
}: {
  engagement: Engagement;
}): React.ReactNode {
  const { canEditAll } = useRole();
  const { inventory, reloadInventory } = useInventory(engagement.id);
  const [dialog, setDialog] = useState<OpenDialog | null>(null);
  const [notice, setNotice] = useState<Notice | null>(null);
  const noticeRef = useRef<HTMLDivElement>(null);
  const directory = resolveEnterpriseFunctions(
    engagement.enterpriseFunctions,
    engagement.functionUnits,
  );
  const functionLabel = (id: string): string =>
    directory.find((fn) => fn.id === id)?.label ?? id;

  // The control that opened a dialog may be gone when it closes, and focus with
  // it. The message about what happened is what to read next.
  useEffect(() => {
    if (notice) {
      noticeRef.current?.focus();
    }
  }, [notice]);

  /** Runs one write. Resolves to what the open dialog should say, or null. */
  const write = async (
    name: string,
    send: () => Promise<unknown>,
    done: string,
  ): Promise<string | null> => {
    setNotice(null);
    try {
      await send();
    } catch (error: unknown) {
      const failure = writeFailure(error, "this application was already removed");
      if (failure.kind === "signed-out") {
        return failure.message;
      }
      await reloadInventory();
      if (failure.kind !== "missing") {
        return failure.message;
      }
      setDialog(null);
      setNotice({
        variant: "warning",
        message: `${name} is no longer in the inventory.`,
      });
      return null;
    }
    await reloadInventory();
    setDialog(null);
    setNotice({ variant: "success", message: done });
    return null;
  };

  const kind = inventory.kind;
  const applications = kind === "ok" ? inventory.applications : [];
  const today = localDay(new Date());

  return (
    <WorkspaceLoadSwitch
      loading={kind === "loading"}
      kind={kind === "loading" ? "ok" : kind}
      loadingMessage="Loading applications…"
      onRetry={() => void reloadInventory()}
    >
      <div className="mx-auto max-w-3xl space-y-4">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <p className="text-sm text-muted-foreground">
            {canEditAll
              ? "What the client runs today. Process steps and initiatives choose from this list."
              : "What the client runs today. A consultant can change this list. You can add to it while you tag a step of your function."}
          </p>
          {canEditAll ? (
            <Button
              className="shrink-0 gap-2"
              onClick={() => setDialog({ kind: "add" })}
            >
              <Plus className="size-4" aria-hidden />
              Add application
            </Button>
          ) : null}
        </div>

        {notice ? (
          <div ref={noticeRef} tabIndex={-1} className="rounded-lg outline-none">
            <StatusBanner
              variant={notice.variant}
              message={notice.message}
              onDismiss={() => setNotice(null)}
            />
          </div>
        ) : null}

        {applications.length === 0 ? (
          <NamedStateFrame
            tone="empty"
            title="No applications yet"
            description="An application is also added here when someone puts it on a process step."
          />
        ) : (
          <ul aria-label="Applications" className="space-y-2">
            {applications.map((application) => (
              <li
                key={application.id}
                className="flex flex-col gap-3 rounded-lg border border-border bg-card p-4 sm:flex-row sm:items-center sm:justify-between"
              >
                <div className="min-w-0 space-y-1 text-sm break-words text-muted-foreground">
                  <p className="text-base font-medium text-foreground">
                    {application.name}
                  </p>
                  <p>{ownerText(application, functionLabel)}</p>
                  <p>
                    {originText(application)} · {ageText(application, today)}
                  </p>
                </div>
                {canEditAll ? (
                  <div className="flex shrink-0 gap-2">
                    <Button
                      size="sm"
                      variant="outline"
                      aria-label={`Edit ${application.name}`}
                      onClick={() => setDialog({ kind: "edit", application })}
                    >
                      Edit
                    </Button>
                    <Button
                      size="sm"
                      variant="destructive"
                      aria-label={`Remove ${application.name}`}
                      onClick={() => setDialog({ kind: "remove", application })}
                    >
                      Remove
                    </Button>
                  </div>
                ) : null}
              </li>
            ))}
          </ul>
        )}

        {canEditAll && dialog && dialog.kind !== "remove" ? (
          <ApplicationDialog
            application={dialog.kind === "edit" ? dialog.application : null}
            directory={directory}
            onSave={(facts) =>
              write(
                facts.name,
                () =>
                  dialog.kind === "edit"
                    ? inventoryService.edit(
                        engagement.id,
                        dialog.application,
                        changedFacts(dialog.application, facts),
                      )
                    : inventoryService.add(engagement.id, facts),
                dialog.kind === "edit"
                  ? `${facts.name} was saved.`
                  : `${facts.name} was added.`,
              )
            }
            onClose={() => setDialog(null)}
          />
        ) : null}
        {canEditAll && dialog?.kind === "remove" ? (
          <RemoveDialog
            title={`Remove ${dialog.application.name}?`}
            confirmLabel="Remove application"
            onRemove={() =>
              write(
                dialog.application.name,
                () =>
                  inventoryService.remove(engagement.id, dialog.application.id),
                `${dialog.application.name} was removed.`,
              )
            }
            onClose={() => setDialog(null)}
          >
            Its owner, origin and age go with it, and this cannot be undone. An
            application that a process step or an initiative names cannot be
            removed.
          </RemoveDialog>
        ) : null}
      </div>
    </WorkspaceLoadSwitch>
  );
}
