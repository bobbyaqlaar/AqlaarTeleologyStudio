"use client";

import { useEffect, useRef, useState } from "react";
import { LoadFailedState } from "@/components/engagements/load-failed-state";
import { StatusBanner } from "@/components/shared/status-banner";
import { Button } from "@/components/ui/button";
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
import { formatDateTime } from "@/lib/format/datetime";
import { engagementService } from "@/lib/services/engagement-service";
import type {
  EnterpriseFunction,
  Participant,
  PeopleSearch,
  Person,
} from "@/lib/types";

const CHOICE =
  "flex items-center gap-3 rounded-lg border border-border px-3 py-2 text-sm has-focus-visible:ring-3 has-focus-visible:ring-ring/50";
const NAME_LENGTH = 120; // engagements_router.ParticipantFields
// engagements_router.PICKER_WINDOW; picker-window.test.ts reads both.
const SIGNED_IN = "within the last 12 months";

function personLabel(person: Person): string {
  const username = person.username ? ` (${person.username})` : "";
  return `${person.name}${username} · signs in as ${person.role} · last seen ${formatDateTime(person.lastSeenAt)}`;
}

/** The people a search finds, as one group of radio buttons. */
function PersonPicker({
  engagementId,
  picked,
  onPick,
  onFailed,
}: {
  engagementId: string;
  picked: Person | null;
  onPick: (person: Person) => void;
  onFailed: () => void;
}): React.ReactNode {
  const [search, setSearch] = useState("");
  const [found, setFound] = useState<PeopleSearch | null>(null);
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const searchFailed = useRef(onFailed);

  useEffect(() => {
    searchFailed.current = onFailed;
  }, [onFailed]);

  useEffect(() => {
    let cancelled = false;
    const timer = window.setTimeout(() => {
      engagementService.findPeople(engagementId, search.trim()).then(
        (result) => {
          if (!cancelled) {
            setFound(result);
            setFailed(false);
          }
        },
        () => {
          if (!cancelled) {
            setFailed(true);
            searchFailed.current();
          }
        },
      );
    }, 250);
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [engagementId, search, attempt]);

  // Someone already picked stays in view when a new search does not match them.
  const shown = found?.people ?? [];
  const choices =
    picked && !shown.some((person) => person.userId === picked.userId)
      ? [picked, ...shown]
      : shown;

  return (
    <div className="space-y-2">
      <Label htmlFor="person-search">Find a person</Label>
      <Input
        id="person-search"
        value={search}
        maxLength={NAME_LENGTH}
        onChange={(event) => setSearch(event.target.value)}
        placeholder="Name or username"
        aria-describedby="person-search-result"
      />
      <p
        id="person-search-result"
        role="status"
        className="text-xs text-muted-foreground"
      >
        {failed || !found
          ? failed
            ? ""
            : "Loading people…"
          : found.total > 0
            ? `Showing ${found.people.length} of ${found.total} who signed in ${SIGNED_IN} and are not on this engagement.`
            : search.trim()
              ? `Nobody who signed in ${SIGNED_IN} matches that, or they are already on this engagement. Someone missing must sign in and open the engagement list once.`
              : `Nobody else has signed in ${SIGNED_IN}. Ask them to sign in and open the engagement list once, then come back.`}
      </p>
      {failed ? (
        <LoadFailedState
          nested
          title="Couldn't load people"
          onRetry={() => {
            setFailed(false);
            setAttempt((value) => value + 1);
          }}
        />
      ) : null}
      {choices.length > 0 ? (
        <fieldset className="space-y-2">
          <legend className="sr-only">Person</legend>
          <div className="max-h-48 space-y-2 overflow-y-auto p-1">
            {choices.map((person) => (
              <label key={person.userId} className={CHOICE}>
                <input
                  type="radio"
                  name="person"
                  className="size-4 shrink-0 accent-primary"
                  checked={picked?.userId === person.userId}
                  onChange={() => onPick(person)}
                />
                <span className="min-w-0 break-words">
                  {personLabel(person)}
                </span>
              </label>
            ))}
          </div>
        </fieldset>
      ) : null}
    </div>
  );
}

interface PersonDialogProps {
  engagementId: string;
  /** The record being changed, or null to add someone. */
  person: Participant | null;
  isSelf: boolean;
  onlyConsultant: boolean;
  directory: readonly EnterpriseFunction[];
  /** The search was refused or lost: this person may have lost their role. */
  onSearchFailed: () => void;
  /** Saves, and resolves to the reason when it did not. */
  onSave: (person: Participant) => Promise<string | null>;
  onClose: () => void;
}

export function PersonDialog({
  engagementId,
  person,
  isSelf,
  onlyConsultant,
  directory,
  onSearchFailed,
  onSave,
  onClose,
}: PersonDialogProps): React.ReactNode {
  const [picked, setPicked] = useState<Person | null>(null);
  const [name, setName] = useState(person?.displayName ?? "");
  const [nameTyped, setNameTyped] = useState(false);
  const [role, setRole] = useState(person?.role ?? "stakeholder");
  const [units, setUnits] = useState<readonly string[]>(
    person?.functionUnits ?? [],
  );
  const [saving, setSaving] = useState(false);
  const [failure, setFailure] = useState<string | null>(null);

  const userId = person?.userId ?? picked?.userId;
  const steppingDown =
    isSelf && person?.role === "consultant" && role === "stakeholder";
  const roles = [
    {
      value: "consultant" as const,
      label: "Consultant",
      detail: "can edit everything and manage people",
      blocked:
        picked && picked.role !== "consultant"
          ? "they do not sign in as a consultant"
          : null,
    },
    {
      value: "stakeholder" as const,
      label: "Stakeholder",
      detail: "comments, edits and approves in their function units",
      blocked: onlyConsultant ? "the only consultant here; add another first" : null,
    },
  ];
  // A function can have left the directory after it was given to someone.
  const known = new Set<string>(directory.map((fn) => fn.id));
  const gone = units.filter((unit) => !known.has(unit));

  const pick = (next: Person): void => {
    setPicked(next);
    if (!nameTyped) {
      setName(next.name.slice(0, NAME_LENGTH));
    }
    if (next.role !== "consultant") {
      setRole("stakeholder");
    }
  };

  const submit = async (): Promise<void> => {
    if (!userId || !name.trim() || saving) {
      return;
    }
    setSaving(true);
    setFailure(null);
    const reason = await onSave({
      userId,
      displayName: name.trim(),
      role,
      functionUnits: units.filter((unit) => known.has(unit)),
    });
    setFailure(reason);
    setSaving(false);
  };

  return (
    <Dialog
      open
      onOpenChange={(open) => {
        if (!open && !saving) {
          onClose();
        }
      }}
    >
      <DialogContent className="max-h-[calc(100dvh-2rem)] overflow-y-auto sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>
            {person ? `Edit ${person.displayName}` : "Add a person"}
          </DialogTitle>
          <DialogDescription>
            {person
              ? "A change applies to the next thing they do."
              : "They can open this engagement as soon as you add them."}
          </DialogDescription>
        </DialogHeader>
        <form
          id="person-form"
          className="space-y-4"
          onSubmit={(event) => {
            event.preventDefault();
            void submit();
          }}
        >
          {person ? null : (
            <PersonPicker
              engagementId={engagementId}
              picked={picked}
              onPick={pick}
              onFailed={onSearchFailed}
            />
          )}
          <div className="space-y-2">
            <Label htmlFor="person-name">Name on this engagement</Label>
            <Input
              id="person-name"
              value={name}
              maxLength={NAME_LENGTH}
              required
              onChange={(event) => {
                setNameTyped(true);
                setName(event.target.value);
              }}
            />
          </div>
          <fieldset className="space-y-2">
            <legend className="text-sm font-medium">Role</legend>
            {roles.map((choice) => (
              <label key={choice.value} className={CHOICE}>
                <input
                  type="radio"
                  name="role"
                  className="size-4 shrink-0 accent-primary"
                  checked={role === choice.value}
                  disabled={choice.blocked !== null}
                  onChange={() => setRole(choice.value)}
                />
                <span>
                  {choice.label}
                  <span className="text-muted-foreground">
                    {" · "}
                    {choice.blocked
                      ? `not possible: ${choice.blocked}`
                      : choice.detail}
                  </span>
                </span>
              </label>
            ))}
          </fieldset>
          <fieldset className="space-y-2">
            <legend className="text-sm font-medium">Function units</legend>
            <p className="text-xs text-muted-foreground">
              {role === "consultant"
                ? "Consultants can edit every function. Used to plan workshops."
                : "With none, they can edit and approve only what belongs to no function."}
            </p>
            <div className="grid gap-2 sm:grid-cols-2">
              {directory.map((fn) => (
                <label key={fn.id} className={CHOICE}>
                  <input
                    type="checkbox"
                    className="size-4 shrink-0 accent-primary"
                    checked={units.includes(fn.id)}
                    onChange={(event) =>
                      setUnits(
                        event.target.checked
                          ? [...units, fn.id]
                          : units.filter((unit) => unit !== fn.id),
                      )
                    }
                  />
                  <span className="min-w-0 break-words">{fn.label}</span>
                </label>
              ))}
            </div>
            {gone.length > 0 ? (
              <p className="text-xs text-muted-foreground">
                No longer in the directory, and dropped when you save:{" "}
                {gone.join(", ")}.
              </p>
            ) : null}
          </fieldset>
        </form>
        {steppingDown ? (
          <StatusBanner
            variant="warning"
            message="You will stop being a consultant here at once. Only another consultant can change it back."
          />
        ) : null}
        {failure ? <StatusBanner variant="error" message={failure} /> : null}
        <DialogFooter>
          <Button variant="outline" disabled={saving} onClick={onClose}>
            Cancel
          </Button>
          <Button
            type="submit"
            form="person-form"
            disabled={saving || !userId || !name.trim()}
          >
            {saving
              ? "Saving…"
              : steppingDown
                ? "Give up consultant role"
                : person
                  ? "Save changes"
                  : "Add to engagement"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
