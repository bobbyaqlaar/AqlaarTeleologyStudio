"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { Plus } from "lucide-react";
import { NamedStateFrame } from "@/components/engagements/named-state-frame";
import { WorkspaceLoadSwitch } from "@/components/engagements/workspace-load-switch";
import { InventoryDialog } from "@/components/inventory/inventory-dialog";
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
  platformText,
} from "@/lib/inventory/inventory";
import { useInventory } from "@/lib/inventory/use-inventory";
import { writeFailure } from "@/lib/people/write-failure";
import { inventoryService } from "@/lib/services/inventory-service";
import type {
  Application,
  Engagement,
  InventoryList,
  Platform,
} from "@/lib/types";

type Entry = Application | Platform;

const LISTS = {
  applications: {
    title: "Applications",
    noun: "application",
    purpose:
      "What the client runs today. Process steps and initiatives choose from this list.",
    readOnly:
      "What the client runs today. A consultant can change this list. You can add to it while you tag a step of your function.",
    empty:
      "An application is also added here when someone puts it on a process step.",
    kept: "An application that a process step or an initiative names cannot be removed.",
    other: "platforms",
  },
  platforms: {
    title: "Platforms",
    noun: "platform",
    purpose:
      "What the client's applications run on. Tick them in the application under “Runs on”.",
    readOnly:
      "What the client's applications run on. A consultant can change this list.",
    empty:
      "Platforms are what the client's applications run on, such as a cloud or a mainframe.",
    kept: "A platform that an application runs on cannot be removed.",
    other: "applications",
  },
} as const;

type OpenDialog =
  | { kind: "add" }
  | { kind: "edit"; entry: Entry }
  | { kind: "remove"; entry: Entry };

interface Notice {
  variant: "success" | "warning";
  message: string;
}

/** One of the client's two lists. Consultants keep it; every member reads it. */
export function InventoryWorkspace({
  engagement,
  list,
}: {
  engagement: Engagement;
  list: InventoryList;
}): React.ReactNode {
  const { title, noun, purpose, readOnly, empty, kept, other } = LISTS[list];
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
      const failure = writeFailure(error, `this ${noun} was already removed`);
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
  const entries: Entry[] = kind === "ok" ? inventory[list] : [];
  const platforms = kind === "ok" ? inventory.platforms : [];
  const today = localDay(new Date());

  return (
    <WorkspaceLoadSwitch
      loading={kind === "loading"}
      kind={kind === "loading" ? "ok" : kind}
      loadingMessage={`Loading ${list}…`}
      onRetry={() => void reloadInventory()}
    >
      <div className="mx-auto max-w-3xl space-y-4">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <p className="text-sm text-muted-foreground">
            {canEditAll ? purpose : readOnly} See also{" "}
            <Link
              href={`/engagements/${engagement.id}/${other}`}
              className="underline underline-offset-4"
            >
              {LISTS[other].title}
            </Link>
            .
          </p>
          {canEditAll ? (
            <Button
              className="shrink-0 gap-2"
              onClick={() => setDialog({ kind: "add" })}
            >
              <Plus className="size-4" aria-hidden />
              Add {noun}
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

        {entries.length === 0 ? (
          <NamedStateFrame
            tone="empty"
            title={`No ${list} yet`}
            description={empty}
          />
        ) : (
          <ul aria-label={title} className="space-y-2">
            {entries.map((entry) => (
              <li
                key={entry.id}
                className="flex flex-col gap-3 rounded-lg border border-border bg-card p-4 sm:flex-row sm:items-center sm:justify-between"
              >
                <div className="min-w-0 space-y-1 text-sm break-words text-muted-foreground">
                  <p className="text-base font-medium text-foreground">
                    {entry.name}
                  </p>
                  <p>{ownerText(entry, functionLabel)}</p>
                  <p>
                    {originText(entry)} · {ageText(entry, today)}
                  </p>
                  {"platformIds" in entry ? (
                    <p>{platformText(entry, platforms)}</p>
                  ) : null}
                </div>
                {canEditAll ? (
                  <div className="flex shrink-0 gap-2">
                    <Button
                      size="sm"
                      variant="outline"
                      aria-label={`Edit ${entry.name}`}
                      onClick={() => setDialog({ kind: "edit", entry })}
                    >
                      Edit
                    </Button>
                    <Button
                      size="sm"
                      variant="destructive"
                      aria-label={`Remove ${entry.name}`}
                      onClick={() => setDialog({ kind: "remove", entry })}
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
          <InventoryDialog
            noun={noun}
            entry={dialog.kind === "edit" ? dialog.entry : null}
            directory={directory}
            platforms={list === "applications" ? platforms : undefined}
            onSave={({ platformIds, ...known }) => {
              const facts =
                list === "applications" ? { ...known, platformIds } : known;
              return write(
                facts.name,
                () =>
                  dialog.kind === "edit"
                    ? inventoryService.edit(
                        engagement.id,
                        list,
                        dialog.entry,
                        changedFacts(dialog.entry, facts),
                      )
                    : inventoryService.add(engagement.id, list, facts),
                dialog.kind === "edit"
                  ? `${facts.name} was saved.`
                  : `${facts.name} was added.`,
              );
            }}
            onClose={() => setDialog(null)}
          />
        ) : null}
        {canEditAll && dialog?.kind === "remove" ? (
          <RemoveDialog
            title={`Remove ${dialog.entry.name}?`}
            confirmLabel={`Remove ${noun}`}
            onRemove={() =>
              write(
                dialog.entry.name,
                () =>
                  inventoryService.remove(engagement.id, list, dialog.entry.id),
                `${dialog.entry.name} was removed.`,
              )
            }
            onClose={() => setDialog(null)}
          >
            Its owner, origin and age go with it, and this cannot be undone.{" "}
            {kept}
          </RemoveDialog>
        ) : null}
      </div>
    </WorkspaceLoadSwitch>
  );
}
