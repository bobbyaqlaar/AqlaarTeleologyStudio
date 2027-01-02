"use client";

import { useState } from "react";
import { Refusal } from "@/components/inventory/refusal";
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
import type {
  Application,
  ApplicationFacts,
  Platform,
  PlatformFacts,
} from "@/lib/types";

const NOT_KNOWN = "Not known";
const ORIGINS: { value: PlatformFacts["origin"]; label: string }[] = [
  { value: null, label: NOT_KNOWN },
  { value: "bought", label: "Bought" },
  { value: "built", label: "Built in-house" },
];

interface InventoryDialogProps {
  noun: "application" | "platform";
  /** Null adds a new one. */
  entry: Application | Platform | null;
  directory: { id: string; label: string }[];
  /** What it can run on. Left out for a platform, which runs on nothing. */
  platforms?: Platform[];
  /** Saves, and resolves to the reason when it did not. */
  onSave: (facts: ApplicationFacts) => Promise<string | null>;
  onClose: () => void;
}

/** Everything known about one entry of a list. Only its name is needed. */
export function InventoryDialog({
  noun,
  entry,
  directory,
  platforms,
  onSave,
  onClose,
}: InventoryDialogProps): React.ReactNode {
  const [facts, setFacts] = useState<ApplicationFacts>({
    platformIds: [],
    ...(entry ?? NOTHING_KNOWN),
  });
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
        // One that was removed meanwhile has no checkbox to take it off with.
        platformIds: facts.platformIds.filter((id) =>
          platforms?.some((platform) => platform.id === id),
        ),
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
            {entry
              ? `Edit ${entry.name}`
              : `Add ${noun === "application" ? "an" : "a"} ${noun}`}
          </DialogTitle>
          <DialogDescription>
            Leave empty what nobody has told you. It then shows as not known.
          </DialogDescription>
        </DialogHeader>
        <form
          id="inventory-form"
          className="min-w-0 space-y-4"
          onSubmit={(event) => {
            event.preventDefault();
            void submit();
          }}
        >
          <div className="space-y-2">
            <Label htmlFor="inventory-name">Name</Label>
            <Input
              id="inventory-name"
              value={facts.name}
              maxLength={NAME_LENGTH}
              required
              onChange={(event) => set({ name: event.target.value })}
            />
          </div>
          <fieldset className="space-y-2">
            <legend className="text-sm font-medium">Owner</legend>
            <Label htmlFor="inventory-function" className="font-normal">
              Function
            </Label>
            <Select
              value={facts.ownerFunction ?? ""}
              onValueChange={(value) => set({ ownerFunction: value || null })}
            >
              <SelectTrigger id="inventory-function" className="w-full">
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
            <Label htmlFor="inventory-contact" className="font-normal">
              Contact
            </Label>
            <Input
              id="inventory-contact"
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
                    name="inventory-origin"
                    className="size-4 accent-primary"
                    checked={facts.origin === choice.value}
                    onChange={() => set({ origin: choice.value })}
                  />
                  {choice.label}
                </label>
              ))}
            </div>
          </fieldset>
          {platforms ? (
            <fieldset className="min-w-0 space-y-2">
              <legend className="text-sm font-medium">Runs on</legend>
              {platforms.length === 0 ? (
                <p className="text-sm text-muted-foreground">
                  No platforms yet. Add them on the Platforms screen, then tick
                  them here.
                </p>
              ) : (
                platforms.map((platform) => (
                  <label
                    key={platform.id}
                    className="flex items-start gap-2 text-sm"
                  >
                    <input
                      type="checkbox"
                      className="mt-0.5 size-4 shrink-0 accent-primary"
                      checked={facts.platformIds.includes(platform.id)}
                      onChange={(event) => {
                        const others = facts.platformIds.filter(
                          (id) => id !== platform.id,
                        );
                        set({
                          platformIds: event.target.checked
                            ? [...others, platform.id].sort()
                            : others,
                        });
                      }}
                    />
                    <span className="min-w-0 break-words">{platform.name}</span>
                  </label>
                ))
              )}
            </fieldset>
          ) : null}
          <div className="space-y-2">
            <Label htmlFor="inventory-since">In use since</Label>
            <Input
              id="inventory-since"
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
        <Refusal reason={failure} />
        <DialogFooter>
          <Button variant="outline" disabled={saving} onClick={onClose}>
            Cancel
          </Button>
          <Button
            type="submit"
            form="inventory-form"
            disabled={saving || !facts.name.trim()}
          >
            {saving
              ? "Saving…"
              : entry
                ? "Save changes"
                : `Add ${noun}`}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
