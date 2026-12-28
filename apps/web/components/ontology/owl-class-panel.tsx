"use client";

import { ConceptFieldInputs } from "@/components/ontology/concept-fields";
import { TechnicalDetails } from "@/components/ontology/technical-details";
import { Button } from "@/components/ui/button";
import {
  type ConceptFields,
  fieldsFromConcept,
} from "@/lib/ontology/concept-form";
import type { EnterpriseFunction, OwlClass } from "@/lib/types";

interface OwlClassPanelProps {
  owlClass: OwlClass | null;
  /** What was typed and is not saved yet; null shows what is stored. */
  draft: ConceptFields | null;
  directory: EnterpriseFunction[];
  canEdit: boolean;
  unsaved: boolean;
  /** Read-only for now: a save is running. */
  locked: boolean;
  /** The answer to the last button clicked here. */
  message: React.ReactNode;
  onChange: (fields: ConceptFields) => void;
  onSave: () => void;
  onDiscard: () => void;
}

export function OwlClassPanel({
  owlClass,
  draft,
  directory,
  canEdit,
  unsaved,
  locked,
  message,
  onChange,
  onSave,
  onDiscard,
}: OwlClassPanelProps): React.ReactNode {
  if (!owlClass) {
    return (
      <div className="rounded-lg border border-dashed border-border p-4 text-sm text-muted-foreground">
        Select a business concept on the graph or list to edit it.
      </div>
    );
  }

  return (
    <div className="space-y-3">
      <form
        aria-label="Business concept"
        className="space-y-4 rounded-lg border border-border bg-card p-4"
        onSubmit={(event) => {
          event.preventDefault();
          if (unsaved && !locked) {
            onSave();
          }
        }}
      >
        <div>
          <p className="text-xs uppercase tracking-wide text-muted-foreground">
            Business concept
          </p>
          <p className="mt-1 break-words font-medium">{owlClass.label}</p>
        </div>

        <ConceptFieldInputs
          idPrefix="concept"
          fields={draft ?? fieldsFromConcept(owlClass)}
          directory={directory}
          disabled={!canEdit || locked}
          onChange={onChange}
        />

        {canEdit ? (
          <div className="flex gap-2">
            <Button type="submit" size="sm" disabled={locked || !unsaved}>
              {locked ? "Saving…" : "Save concept"}
            </Button>
            {unsaved ? (
              <Button
                type="button"
                size="sm"
                variant="outline"
                disabled={locked}
                onClick={onDiscard}
              >
                Discard changes
              </Button>
            ) : null}
          </div>
        ) : null}

        <TechnicalDetails summary="Technical details (concept URI)">
          <p className="break-all font-mono text-[10px] text-muted-foreground">
            {owlClass.uri}
          </p>
        </TechnicalDetails>
      </form>
      {message}
    </div>
  );
}
