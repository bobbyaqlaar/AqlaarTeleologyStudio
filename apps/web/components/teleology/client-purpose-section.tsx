"use client";

import { useCallback, useEffect, useState } from "react";
import { ClientPurposeDialog } from "@/components/teleology/client-purpose-dialog";
import { StatusBanner } from "@/components/shared/status-banner";
import { Button } from "@/components/ui/button";
import { runWorkspaceLoad, type WorkspaceLoadKind } from "@/lib/api/workspace-load";
import { ORG_THEMES } from "@/lib/constants/org-themes";
import { useRole } from "@/lib/context/role-context";
import { formatDateTime } from "@/lib/format/datetime";
import { writeFailure } from "@/lib/people/write-failure";
import { purposeService } from "@/lib/services/purpose-service";
import type { ClientPurpose, ClientPurposeWrite } from "@/lib/types";

/** Undefined until it was read; null when nobody has written it. */
type Read = ClientPurpose | null | undefined;

/** What the client is for: first on Target State (PB-109). Consultants edit it. */
export function ClientPurposeSection({
  engagementId,
}: {
  engagementId: string;
}): React.ReactNode {
  const { canEditAll } = useRole();
  const [purpose, setPurpose] = useState<Read>(undefined);
  const [kind, setKind] = useState<WorkspaceLoadKind>("ok");
  const [editing, setEditing] = useState(false);
  const [saved, setSaved] = useState(false);

  const load = useCallback(
    () =>
      runWorkspaceLoad(async () => {
        setPurpose(await purposeService.get(engagementId));
      }, setKind),
    [engagementId],
  );

  useEffect(() => {
    const timer = window.setTimeout(() => void load(), 0);
    return () => window.clearTimeout(timer);
  }, [load]);

  const save = async (next: ClientPurposeWrite): Promise<string | null> => {
    setSaved(false);
    try {
      setPurpose(await purposeService.write(engagementId, next));
    } catch (error: unknown) {
      const failure = writeFailure(error, "you are no longer on this engagement");
      if (failure.kind === "refused" || failure.kind === "unavailable") {
        await load(); // so that closing the dialog shows what is stored now
      }
      return failure.kind === "unavailable"
        ? "The service did not answer, so this may not have been saved. Close this and look at the purpose, then try again."
        : failure.message;
    }
    setKind("ok");
    setEditing(false);
    setSaved(true);
    return null;
  };

  return (
    <section
      aria-labelledby="client-purpose"
      className="space-y-3 rounded-xl border border-border bg-card px-5 py-4"
    >
      <div className="flex items-start justify-between gap-3">
        <h2
          id="client-purpose"
          className="text-xs font-medium tracking-wide text-muted-foreground uppercase"
        >
          The client&apos;s purpose
        </h2>
        {canEditAll && kind === "ok" && purpose !== undefined ? (
          <Button
            size="sm"
            variant="outline"
            className="shrink-0"
            onClick={() => {
              setSaved(false);
              setEditing(true);
            }}
          >
            Edit purpose
          </Button>
        ) : null}
      </div>

      {saved ? (
        <StatusBanner
          variant="success"
          message="The purpose was saved."
          onDismiss={() => setSaved(false)}
        />
      ) : null}

      {kind === "auth" ? (
        <p className="text-sm text-muted-foreground">
          Sign in to read the client&apos;s purpose.
        </p>
      ) : kind === "error" ? (
        <StatusBanner
          variant="error"
          message="The client's purpose could not be read."
          actionLabel="Retry"
          onAction={() => void load()}
        />
      ) : purpose === undefined ? (
        <p className="text-sm text-muted-foreground">Loading the purpose…</p>
      ) : purpose === null ? (
        <p className="text-sm text-muted-foreground">
          Nobody has written it yet.
          {canEditAll ? "" : " A consultant writes it."}
        </p>
      ) : (
        <PurposeText purpose={purpose} />
      )}

      {canEditAll && editing && purpose !== undefined ? (
        <ClientPurposeDialog
          purpose={purpose}
          onSave={save}
          onClose={() => setEditing(false)}
        />
      ) : null}
    </section>
  );
}

function PurposeText({ purpose }: { purpose: ClientPurpose }): React.ReactNode {
  const stated = ORG_THEMES.filter(
    (value) => purpose.ambitions[value.id].length > 0,
  );
  return (
    <div className="space-y-3 break-words">
      <p dir="auto">{purpose.statement}</p>
      {stated.length > 0 ? (
        <dl className="grid gap-3 text-sm sm:grid-cols-2 xl:grid-cols-4">
          {stated.map((value) => (
            <div key={value.id} className="min-w-0">
              <dt className="font-medium">{value.label}</dt>
              {purpose.ambitions[value.id].map((line, index) => (
                <dd key={index} dir="auto" className="text-muted-foreground">
                  {line}
                </dd>
              ))}
            </div>
          ))}
        </dl>
      ) : null}
      <p className="text-xs text-muted-foreground">
        Last changed by {purpose.updatedBy}, {formatDateTime(purpose.updatedAt)}
      </p>
    </div>
  );
}
