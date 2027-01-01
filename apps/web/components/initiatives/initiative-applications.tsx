"use client";

import { X } from "lucide-react";
import { useRef, useState } from "react";
import { ApplicationPicker } from "@/components/inventory/application-picker";
import { StatusBanner } from "@/components/shared/status-banner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  EFFECTS,
  NOTE_LENGTH,
  type PickedApplication,
} from "@/lib/initiatives/initiative-form";
import type { InventoryView } from "@/lib/inventory/inventory";

interface InitiativeApplicationsProps {
  picked: PickedApplication[];
  inventory: InventoryView;
  nameOf: (id: string) => string;
  locked: boolean;
  onChange: (picked: PickedApplication[]) => void;
  /** Adds a new one to the client's list and picks it. Resolves to why not. */
  onAdd: (name: string) => Promise<string | null>;
  onRetry: () => void;
}

/** What the initiative in the form replaces or changes (PB-108). */
export function InitiativeApplications({
  picked,
  inventory,
  nameOf,
  locked,
  onChange,
  onAdd,
  onRetry,
}: InitiativeApplicationsProps): React.ReactNode {
  const section = useRef<HTMLFieldSetElement>(null);
  const [failure, setFailure] = useState<string | null>(null);
  const set = (id: string, patch: Partial<PickedApplication>): void =>
    onChange(
      picked.map((item) =>
        item.applicationId === id ? { ...item, ...patch } : item,
      ),
    );

  return (
    <fieldset
      ref={section}
      tabIndex={-1}
      className="min-w-0 space-y-2 outline-none"
    >
      <legend className="text-sm font-medium">
        Applications it replaces or changes
      </legend>
      {picked.map(({ applicationId: id, effect, note }) => (
        <fieldset
          key={id}
          className="min-w-0 space-y-2 rounded-md border border-border p-3"
        >
          <legend className="sr-only">{nameOf(id)}</legend>
          <div className="flex items-start justify-between gap-2">
            <p className="min-w-0 text-sm font-medium break-words">
              {nameOf(id)}
            </p>
            <Button
              type="button"
              size="icon-sm"
              variant="ghost"
              aria-label={`Remove ${nameOf(id)}`}
              onClick={() => {
                onChange(picked.filter((item) => item.applicationId !== id));
                // This button goes, and the focus would go with it.
                section.current?.focus();
              }}
            >
              <X className="size-4" />
            </Button>
          </div>
          <div className="flex flex-wrap gap-4">
            {EFFECTS.map((choice, index) => (
              <label key={choice.id} className="flex items-center gap-2 text-sm">
                <input
                  type="radio"
                  // Just added, so this is the next question.
                  autoFocus={effect === null && index === 0}
                  name={`initiative-effect-${id}`}
                  className="size-4 accent-primary"
                  checked={effect === choice.id}
                  onChange={() => set(id, { effect: choice.id })}
                />
                {choice.label}
              </label>
            ))}
          </div>
          <div className="space-y-1.5">
            <Label
              htmlFor={`initiative-note-${id}`}
              className="text-xs text-muted-foreground"
            >
              What changes (optional)
            </Label>
            <Input
              id={`initiative-note-${id}`}
              value={note}
              maxLength={NOTE_LENGTH}
              placeholder="Which features, if not all of it"
              onChange={(event) => set(id, { note: event.target.value })}
            />
          </div>
        </fieldset>
      ))}
      <ApplicationPicker
        inventory={inventory}
        value={null}
        placeholder="Add application…"
        exclude={picked.map((item) => item.applicationId)}
        disabled={locked}
        onPick={(id) => {
          if (id !== null) {
            onChange([...picked, { applicationId: id, effect: null, note: "" }]);
          }
        }}
        onAdd={async (name) => {
          setFailure(null);
          const reason = await onAdd(name);
          setFailure(reason);
          return reason === null;
        }}
        onRetry={onRetry}
      />
      <p className="text-xs text-muted-foreground">
        A name you type under “Another application…” joins the client&apos;s list
        at once, also if you discard this form.
      </p>
      {failure ? <StatusBanner variant="error" message={failure} /> : null}
    </fieldset>
  );
}
