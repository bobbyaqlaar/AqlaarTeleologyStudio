"use client";

import { useState } from "react";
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
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  EARLIEST_DATE,
  localDay,
  NAME_LENGTH,
  NOTHING_KNOWN,
} from "@/lib/inventory/inventory";
import type { Application, ApplicationFacts } from "@/lib/types";

const NOT_KNOWN = "Not known";
const ORIGINS: { value: ApplicationFacts["origin"]; label: string }[] = [
  { value: null, label: NOT_KNOWN },
  { value: "bought", label: "Bought" },
  { value: "built", label: "Built in-house" },
];

interface ApplicationDialogProps {
  /** Null adds a new one. */
  application: Application | null;
  directory: { id: string; label: string }[];
  /** Saves, and resolves to the reason when it did not. */
  onSave: (facts: ApplicationFacts) => Promise<string | null>;
  onClose: () => void;
}

/** Everything known about one application. Only its name is needed. */
export function ApplicationDialog({
  application,
  directory,
  onSave,
  onClose,
}: ApplicationDialogProps): React.ReactNode {
  const [facts, setFacts] = useState<ApplicationFacts>(
    application ?? NOTHING_KNOWN,
  );
  const [saving, setSaving] = useState(false);
  const [failure, setFailure] = useState<string | null>(null);
  const set = (patch: Partial<ApplicationFacts>): void =>
    setFacts((current) => ({ ...current, ...patch }));

  const submit = async (): Promise<void> => {
    if (saving) {
      return;
    }
    setSaving(true);
    setFailure(null);
    setFailure(
      await onSave({
        name: facts.name.trim(),
        ownerFunction: facts.ownerFunction,
        ownerContact: facts.ownerContact?.trim() || null,
        origin: facts.origin,
        inUseSince: facts.inUseSince,
        inUseSinceApproximate: facts.inUseSinceApproximate,
      }),
    );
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
          <DialogTitle className="break-words">
            {application ? `Edit ${application.name}` : "Add an application"}
          </DialogTitle>
          <DialogDescription>
            Leave empty what nobody has told you. It then shows as not known.
          </DialogDescription>
        </DialogHeader>
        <form
          id="application-form"
          className="space-y-4"
          onSubmit={(event) => {
            event.preventDefault();
            void submit();
          }}
        >
          <div className="space-y-2">
            <Label htmlFor="application-name">Name</Label>
            <Input
              id="application-name"
              value={facts.name}
              maxLength={NAME_LENGTH}
              required
              onChange={(event) => set({ name: event.target.value })}
            />
          </div>
          <fieldset className="space-y-2">
            <legend className="text-sm font-medium">Owner</legend>
            <Label htmlFor="application-function" className="font-normal">
              Function
            </Label>
            <Select
              value={facts.ownerFunction ?? ""}
              onValueChange={(value) => set({ ownerFunction: value || null })}
            >
              <SelectTrigger id="application-function" className="w-full">
                <SelectValue>
                  {facts.ownerFunction === null
                    ? NOT_KNOWN
                    : (directory.find((fn) => fn.id === facts.ownerFunction)
                        ?.label ?? facts.ownerFunction)}
                </SelectValue>
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="">{NOT_KNOWN}</SelectItem>
                {directory.map((fn) => (
                  <SelectItem key={fn.id} value={fn.id}>
                    {fn.label}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
            <Label htmlFor="application-contact" className="font-normal">
              Contact
            </Label>
            <Input
              id="application-contact"
              value={facts.ownerContact ?? ""}
              maxLength={NAME_LENGTH}
              placeholder="A team or a person"
              onChange={(event) => set({ ownerContact: event.target.value })}
            />
          </fieldset>
          <fieldset className="space-y-2">
            <legend className="text-sm font-medium">Bought or built</legend>
            <div className="flex flex-wrap gap-x-4 gap-y-2">
              {ORIGINS.map((choice) => (
                <label
                  key={choice.label}
                  className="flex items-center gap-2 text-sm"
                >
                  <input
                    type="radio"
                    name="application-origin"
                    className="size-4 accent-primary"
                    checked={facts.origin === choice.value}
                    onChange={() => set({ origin: choice.value })}
                  />
                  {choice.label}
                </label>
              ))}
            </div>
          </fieldset>
          <div className="space-y-2">
            <Label htmlFor="application-since">In use since</Label>
            <Input
              id="application-since"
              type="date"
              className="w-fit"
              min={EARLIEST_DATE}
              max={localDay(new Date())}
              value={facts.inUseSince ?? ""}
              onChange={(event) => {
                const inUseSince = event.target.value || null;
                set({
                  inUseSince,
                  inUseSinceApproximate:
                    inUseSince !== null && facts.inUseSinceApproximate,
                });
              }}
            />
            <label className="flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                className="size-4 accent-primary"
                disabled={facts.inUseSince === null}
                checked={facts.inUseSinceApproximate}
                onChange={(event) =>
                  set({ inUseSinceApproximate: event.target.checked })
                }
              />
              This date is approximate, so show the year only
            </label>
          </div>
        </form>
        {failure ? <StatusBanner variant="error" message={failure} /> : null}
        <DialogFooter>
          <Button variant="outline" disabled={saving} onClick={onClose}>
            Cancel
          </Button>
          <Button
            type="submit"
            form="application-form"
            disabled={saving || !facts.name.trim()}
          >
            {saving
              ? "Saving…"
              : application
                ? "Save changes"
                : "Add application"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
