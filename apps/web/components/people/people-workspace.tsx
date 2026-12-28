"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { UserPlus } from "lucide-react";
import { NamedStateFrame } from "@/components/engagements/named-state-frame";
import { PersonDialog } from "@/components/people/person-dialog";
import { RemovePersonDialog } from "@/components/people/remove-person-dialog";
import { StatusBanner } from "@/components/shared/status-banner";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { engagementRole, ownRecord } from "@/lib/auth/engagement-role";
import { BackendApiError } from "@/lib/api/backend";
import { resolveEnterpriseFunctions } from "@/lib/constants/function-units";
import { useRole } from "@/lib/context/role-context";
import { writeFailure } from "@/lib/people/write-failure";
import { engagementService } from "@/lib/services/engagement-service";
import type { Engagement, Participant } from "@/lib/types";

type OpenDialog =
  | { kind: "add" }
  | { kind: "edit"; person: Participant }
  | { kind: "remove"; person: Participant };

interface Notice {
  variant: "success" | "warning" | "error";
  message: string;
}

/** Everyone on an engagement. Consultants on it can add, change and remove. */
export function PeopleWorkspace({
  initial,
}: {
  initial: Engagement;
}): React.ReactNode {
  const router = useRouter();
  const { signInRole, userId, setParticipantRecord } = useRole();
  const [engagement, setEngagement] = useState(initial);
  const [dialog, setDialog] = useState<OpenDialog | null>(null);
  const [notice, setNotice] = useState<Notice | null>(null);
  const [gone, setGone] = useState(false);
  const noticeRef = useRef<HTMLDivElement>(null);

  const own = ownRecord(engagement.participants, userId);
  const canManage =
    own !== null && engagementRole(signInRole, own.role) === "consultant";
  const directory = resolveEnterpriseFunctions(
    engagement.enterpriseFunctions,
    engagement.functionUnits,
  );
  const labels = new Map<string, string>(
    directory.map((fn) => [fn.id, fn.label]),
  );
  const consultants = engagement.participants.filter(
    (person) => person.role === "consultant",
  );
  const isOnlyConsultant = (person: Participant): boolean =>
    consultants.length === 1 && consultants[0].userId === person.userId;

  // The control that opened a dialog may be gone when it closes, and focus with
  // it. The message about what happened is what to read next.
  useEffect(() => {
    if (notice) {
      noticeRef.current?.focus();
    }
  }, [notice]);

  // Someone else can change the list while this page is open. An open dialog
  // keeps the list it was opened on: its save is compared with what is stored.
  useEffect(() => {
    if (dialog) {
      return;
    }
    let cancelled = false;
    const onFocus = (): void => {
      engagementService.get(initial.id).then(
        (next) => {
          if (next && !cancelled) {
            setEngagement(next);
          }
        },
        (error: unknown) => {
          const removed =
            error instanceof BackendApiError && error.status === 404;
          if (removed && !cancelled) {
            setGone(true);
          }
        },
      );
    };
    window.addEventListener("focus", onFocus);
    return () => {
      cancelled = true;
      window.removeEventListener("focus", onFocus);
    };
  }, [dialog, initial.id]);

  const adopt = (next: Engagement): void => {
    setEngagement(next);
    setParticipantRecord(ownRecord(next.participants, userId));
  };

  const finish = (message: Notice): void => {
    setDialog(null);
    setNotice(message);
  };

  /**
   * Reads the list again after a failure. Null when it could not be read, or
   * when this person may no longer change it, which is then said on the page.
   */
  const recheck = async (): Promise<Engagement | null> => {
    try {
      const next = await engagementService.get(engagement.id);
      if (!next) {
        return null;
      }
      adopt(next);
      const me = ownRecord(next.participants, userId);
      if (me && engagementRole(signInRole, me.role) === "consultant") {
        return next;
      }
      finish({
        variant: "warning",
        message:
          "You are no longer a consultant on this engagement, so you cannot change this list.",
      });
    } catch (error: unknown) {
      if (error instanceof BackendApiError && error.status === 404) {
        setGone(true);
      }
    }
    return null;
  };

  /** Runs one write. Resolves to what the open dialog should say, or null. */
  const write = async (
    person: Participant,
    send: () => Promise<Engagement>,
    done: string,
  ): Promise<string | null> => {
    setNotice(null);
    try {
      const next = await send();
      if (ownRecord(next.participants, userId) === null) {
        router.push("/engagements");
        return null;
      }
      adopt(next);
      finish({ variant: "success", message: done });
      return null;
    } catch (error: unknown) {
      const failure = writeFailure(error);
      if (failure.kind === "signed-out") {
        return failure.message;
      }
      const next = await recheck();
      if (!next) {
        return failure.message;
      }
      if (failure.kind === "missing") {
        finish({
          variant: "warning",
          message: `${person.displayName} is no longer on this engagement.`,
        });
        return null;
      }
      const stored = ownRecord(next.participants, person.userId);
      if (dialog?.kind === "edit" && stored && changed(dialog.person, stored)) {
        // The next save is compared with what is stored now, so it is a choice.
        setDialog({ kind: "edit", person: stored });
        return `${failure.message} Now stored: ${summary(stored)}. Save again to replace that.`;
      }
      return failure.message;
    }
  };

  const summary = (person: Participant): string =>
    [
      person.displayName,
      person.role,
      unitLabels(person) || "no function units",
    ].join(", ");

  const unitLabels = (person: Participant): string =>
    (person.functionUnits ?? [])
      .map((unit) => labels.get(unit) ?? unit)
      .join(", ");

  if (gone) {
    return (
      <NamedStateFrame
        tone="error"
        title="You are no longer on this engagement"
        description="You were removed from it, or it was deleted."
      >
        <Link href="/engagements" className={buttonVariants()}>
          Back to engagements
        </Link>
      </NamedStateFrame>
    );
  }

  return (
    <div className="mx-auto max-w-3xl space-y-4">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <p className="text-sm text-muted-foreground">
          {canManage
            ? "Everyone who can open this engagement. Stakeholders edit and approve in their function units."
            : "Everyone who can open this engagement. A consultant on it can change this list."}
        </p>
        {canManage ? (
          <Button
            className="shrink-0 gap-2"
            onClick={() => setDialog({ kind: "add" })}
          >
            <UserPlus className="size-4" aria-hidden />
            Add person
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

      <ul aria-label="People on this engagement" className="space-y-2">
        {engagement.participants.map((person) => (
          <li
            key={person.userId}
            className="flex flex-col gap-3 rounded-lg border border-border bg-card p-4 sm:flex-row sm:items-center sm:justify-between"
          >
            <div className="min-w-0 space-y-1">
              <p className="flex flex-wrap items-center gap-2">
                <span className="min-w-0 font-medium break-words">
                  {person.displayName}
                </span>
                {person.userId === userId ? (
                  <span className="text-sm text-muted-foreground">(you)</span>
                ) : null}
                <Badge
                  variant={person.role === "consultant" ? "default" : "secondary"}
                  className="capitalize"
                >
                  {person.role}
                </Badge>
              </p>
              <p className="text-sm break-words text-muted-foreground">
                {unitLabels(person) ||
                  (person.role === "consultant"
                    ? "Every function"
                    : "No function units")}
              </p>
              {canManage && isOnlyConsultant(person) ? (
                <p className="text-xs text-muted-foreground">
                  The only consultant. Add another before removing this one.
                </p>
              ) : null}
            </div>
            {canManage ? (
              <div className="flex shrink-0 gap-2">
                <Button
                  size="sm"
                  variant="outline"
                  aria-label={`Edit ${person.displayName}`}
                  onClick={() => setDialog({ kind: "edit", person })}
                >
                  Edit
                </Button>
                {isOnlyConsultant(person) ? null : (
                  <Button
                    size="sm"
                    variant="destructive"
                    aria-label={
                      person.userId === userId
                        ? "Leave this engagement"
                        : `Remove ${person.displayName}`
                    }
                    onClick={() => setDialog({ kind: "remove", person })}
                  >
                    {person.userId === userId ? "Leave" : "Remove"}
                  </Button>
                )}
              </div>
            ) : null}
          </li>
        ))}
      </ul>

      {canManage && dialog && dialog.kind !== "remove" ? (
        <PersonDialog
          engagementId={engagement.id}
          person={dialog.kind === "edit" ? dialog.person : null}
          isSelf={dialog.kind === "edit" && dialog.person.userId === userId}
          onlyConsultant={
            dialog.kind === "edit" && isOnlyConsultant(dialog.person)
          }
          directory={directory}
          onSearchFailed={() => void recheck()}
          onSave={(person) =>
            write(
              person,
              () =>
                dialog.kind === "edit"
                  ? engagementService.changeParticipant(
                      engagement.id,
                      person,
                      dialog.person,
                    )
                  : engagementService.addParticipant(engagement.id, person),
              dialog.kind === "edit"
                ? `${person.displayName} was saved.`
                : `${person.displayName} was added.`,
            )
          }
          onClose={() => setDialog(null)}
        />
      ) : null}
      {canManage && dialog?.kind === "remove" ? (
        <RemovePersonDialog
          person={dialog.person}
          isSelf={dialog.person.userId === userId}
          onRemove={() =>
            write(
              dialog.person,
              () =>
                engagementService.removeParticipant(
                  engagement.id,
                  dialog.person.userId,
                ),
              `${dialog.person.displayName} was removed.`,
            )
          }
          onClose={() => setDialog(null)}
        />
      ) : null}
    </div>
  );
}

/** Whether the stored record moved on since the editor was opened on it. */
function changed(opened: Participant, stored: Participant): boolean {
  const facts = (person: Participant): string =>
    JSON.stringify([
      person.displayName,
      person.role,
      person.functionUnits ?? [],
    ]);
  return facts(opened) !== facts(stored);
}
