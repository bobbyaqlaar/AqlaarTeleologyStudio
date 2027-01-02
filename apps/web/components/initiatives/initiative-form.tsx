"use client";

import { BusinessValues } from "@/components/shared/business-values";
import {
  namedValues,
  NO_VALUE_NAMED,
  type InitiativeFields,
} from "@/lib/initiatives/initiative-form";
import type { InitiativeHorizon } from "@/lib/types";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";

export interface Choice {
  id: string;
  label: string;
}

const HORIZONS: { id: InitiativeHorizon; label: string }[] = [
  { id: "now", label: "Now" },
  { id: "next", label: "Next" },
  { id: "later", label: "Later" },
];

interface InitiativeFormProps {
  title: string;
  fields: InitiativeFields;
  processes: Choice[];
  functions: Choice[];
  /** The part that says which applications it replaces or changes. */
  applications: React.ReactNode;
  unsaved: boolean;
  /** Read-only for now: a save or a draft is running. */
  locked: boolean;
  /** The answer to the last button clicked here. */
  message: React.ReactNode;
  onChange: (fields: InitiativeFields) => void;
  onSave: () => void;
  onDiscard: () => void;
}

function ChoiceBoxes({
  legend,
  choices,
  picked,
  onChange,
}: {
  legend: string;
  choices: Choice[];
  picked: string[];
  onChange: (picked: string[]) => void;
}): React.ReactNode {
  return (
    <fieldset className="space-y-2">
      <legend className="text-sm font-medium">{legend}</legend>
      <div className="flex flex-wrap gap-x-4 gap-y-2">
        {choices.map((choice) => (
          <label key={choice.id} className="flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              className="size-4 accent-primary"
              checked={picked.includes(choice.id)}
              onChange={(event) =>
                onChange(
                  event.target.checked
                    ? [...picked, choice.id]
                    : picked.filter((id) => id !== choice.id),
                )
              }
            />
            {choice.label}
          </label>
        ))}
      </div>
    </fieldset>
  );
}

/** Writes a new initiative or edits a draft one, in place (PB-110). */
export function InitiativeForm({
  title,
  fields,
  processes,
  functions,
  applications,
  unsaved,
  locked,
  message,
  onChange,
  onSave,
  onDiscard,
}: InitiativeFormProps): React.ReactNode {
  const set = (patch: Partial<InitiativeFields>): void =>
    onChange({ ...fields, ...patch });

  return (
    <form
      aria-label={title}
      className="space-y-4 rounded-lg border border-primary/50 bg-card p-4"
      onSubmit={(event) => {
        event.preventDefault();
        onSave();
      }}
    >
      <h3 className="font-medium">{title}</h3>
      <fieldset disabled={locked} className="min-w-0 space-y-4">
        <div className="space-y-1.5">
          <Label htmlFor="initiative-name">Name</Label>
          <Input
            id="initiative-name"
            autoFocus
            value={fields.name}
            onChange={(event) => set({ name: event.target.value })}
          />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="initiative-narrative">Summary</Label>
          <Textarea
            id="initiative-narrative"
            value={fields.narrative}
            onChange={(event) => set({ narrative: event.target.value })}
          />
        </div>
        <fieldset className="space-y-2">
          <legend className="text-sm font-medium">Timing</legend>
          <div className="flex flex-wrap gap-4">
            {HORIZONS.map((item) => (
              <label key={item.id} className="flex items-center gap-2 text-sm">
                <input
                  type="radio"
                  name="initiative-horizon"
                  className="size-4 accent-primary"
                  checked={fields.horizon === item.id}
                  onChange={() => set({ horizon: item.id })}
                />
                {item.label}
              </label>
            ))}
          </div>
        </fieldset>
        <ChoiceBoxes
          legend="Processes"
          choices={processes}
          picked={fields.streams}
          onChange={(streams) => set({ streams })}
        />
        <ChoiceBoxes
          legend="Functions"
          choices={functions}
          picked={fields.functionUnits}
          onChange={(functionUnits) => set({ functionUnits })}
        />
        {applications}
        <fieldset className="space-y-2">
          <legend className="text-sm font-medium">Business values</legend>
          <p className="text-xs text-muted-foreground">
            The effect you expect on each. Leave empty what it does not move.
          </p>
          <BusinessValues className="space-y-2">
            {(theme) => (
              <div key={theme.id} className="space-y-1.5">
                <Label
                  htmlFor={`initiative-${theme.id}`}
                  className="text-xs text-muted-foreground"
                >
                  {theme.label}
                </Label>
                <Input
                  id={`initiative-${theme.id}`}
                  value={fields.orgImpact[theme.id] ?? ""}
                  onChange={(event) =>
                    set({
                      orgImpact: {
                        ...fields.orgImpact,
                        [theme.id]: event.target.value,
                      },
                    })
                  }
                />
              </div>
            )}
          </BusinessValues>
          {namedValues(fields.orgImpact).length === 0 ? (
            <p className="text-sm">
              {NO_VALUE_NAMED}. You can still save and accept it.
            </p>
          ) : null}
        </fieldset>
        <div className="space-y-1.5">
          <Label htmlFor="initiative-gaps">Gaps it covers, one per line</Label>
          <Textarea
            id="initiative-gaps"
            value={fields.consolidates.join("\n")}
            onChange={(event) =>
              set({
                consolidates: event.target.value
                  ? event.target.value.split("\n")
                  : [],
              })
            }
          />
        </div>
        <div className="flex gap-2 border-t border-border/70 pt-3">
          <Button type="submit" size="sm">
            Save initiative
          </Button>
          <Button type="button" size="sm" variant="outline" onClick={onDiscard}>
            {unsaved ? "Discard changes" : "Close"}
          </Button>
        </div>
      </fieldset>
      {message}
    </form>
  );
}
