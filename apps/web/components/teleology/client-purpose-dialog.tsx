"use client";

import { useState } from "react";
import { Refusal } from "@/components/inventory/refusal";
import { BusinessValues } from "@/components/shared/business-values";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { NOTE_LENGTH } from "@/lib/initiatives/initiative-form";
import {
  fieldsFromPurpose,
  purposeProblem,
  purposeToSave,
} from "@/lib/teleology/purpose";
import type { ClientPurpose, ClientPurposeWrite } from "@/lib/types";

interface ClientPurposeDialogProps {
  /** Null when nobody has written it yet. */
  purpose: ClientPurpose | null;
  /** Saves, and resolves to the reason when it did not. */
  onSave: (purpose: ClientPurposeWrite) => Promise<string | null>;
  onClose: () => void;
}

/** What the client is for. Only the statement is needed. */
export function ClientPurposeDialog({
  purpose,
  onSave,
  onClose,
}: ClientPurposeDialogProps): React.ReactNode {
  // The version this dialog opened: the page can read a newer one behind it.
  const [opened] = useState(purpose);
  const [fields, setFields] = useState(() => fieldsFromPurpose(purpose));
  const [saving, setSaving] = useState(false);
  const [failure, setFailure] = useState<string | null>(null);

  const submit = async (): Promise<void> => {
    if (saving) {
      return;
    }
    const problem = purposeProblem(fields);
    if (problem) {
      setFailure(problem);
      return;
    }
    setSaving(true);
    setFailure(null);
    setFailure(await onSave(purposeToSave(opened, fields)));
    setSaving(false);
  };

  return (
    // A click beside it does not throw away what was typed.
    <Dialog
      open
      disablePointerDismissal
      onOpenChange={(open) => {
        if (!open && !saving) {
          onClose();
        }
      }}
    >
      <DialogContent className="max-h-[calc(100dvh-2rem)] overflow-y-auto sm:max-w-2xl">
        <DialogHeader>
          <DialogTitle>The client&apos;s purpose</DialogTitle>
          <DialogDescription>
            Why the client is in business, and what it wants for each business
            value. Leave empty what nobody has said.
          </DialogDescription>
        </DialogHeader>
        <form
          id="purpose-form"
          className="min-w-0 space-y-4"
          onSubmit={(event) => {
            event.preventDefault();
            void submit();
          }}
        >
          <div className="space-y-1.5">
            <Label htmlFor="purpose-statement">Purpose</Label>
            <p id="purpose-statement-hint" className="text-xs text-muted-foreground">
              One paragraph, at most {NOTE_LENGTH} characters.
            </p>
            <Textarea
              id="purpose-statement"
              aria-describedby="purpose-statement-hint"
              value={fields.statement}
              maxLength={NOTE_LENGTH}
              disabled={saving}
              onChange={(event) =>
                setFields({ ...fields, statement: event.target.value })
              }
            />
          </div>
          <fieldset disabled={saving} className="min-w-0 space-y-2">
            <legend className="text-sm font-medium">Business values</legend>
            <p className="text-xs text-muted-foreground">One ambition per line.</p>
            <BusinessValues className="grid gap-3 sm:grid-cols-2">
              {(value) => (
                <div key={value.id} className="min-w-0 space-y-1.5">
                  <Label htmlFor={`purpose-${value.id}`}>{value.label}</Label>
                  <p
                    id={`purpose-${value.id}-hint`}
                    className="text-xs text-muted-foreground"
                  >
                    {value.description}
                  </p>
                  <Textarea
                    id={`purpose-${value.id}`}
                    aria-describedby={`purpose-${value.id}-hint`}
                    value={fields.ambitions[value.id]}
                    onChange={(event) =>
                      setFields({
                        ...fields,
                        ambitions: {
                          ...fields.ambitions,
                          [value.id]: event.target.value,
                        },
                      })
                    }
                  />
                </div>
              )}
            </BusinessValues>
          </fieldset>
        </form>
        <Refusal reason={failure} />
        <DialogFooter>
          <Button variant="outline" disabled={saving} onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" form="purpose-form" disabled={saving}>
            {saving ? "Saving…" : "Save purpose"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
