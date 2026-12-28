"use client";

import { Plus } from "lucide-react";
import { ConceptFieldInputs } from "@/components/ontology/concept-fields";
import { Button } from "@/components/ui/button";
import type { ConceptFields } from "@/lib/ontology/concept-form";
import type { EnterpriseFunction } from "@/lib/types";

interface AddConceptPanelProps {
  /** Null while the form is closed. */
  fields: ConceptFields | null;
  directory: EnterpriseFunction[];
  /** Read-only for now: a save is running. */
  locked: boolean;
  /** The answer to the last button clicked here. */
  message: React.ReactNode;
  onOpen: () => void;
  onChange: (fields: ConceptFields) => void;
  onAdd: () => void;
  onCancel: () => void;
}

/** Adds a business concept the template does not have (plan S16). */
export function AddConceptPanel({
  fields,
  directory,
  locked,
  message,
  onOpen,
  onChange,
  onAdd,
  onCancel,
}: AddConceptPanelProps): React.ReactNode {
  return (
    <div className="space-y-3">
      {fields ? (
        <form
          aria-label="New business concept"
          className="space-y-4 rounded-lg border border-primary/50 bg-card p-4"
          onSubmit={(event) => {
            event.preventDefault();
            onAdd();
          }}
        >
          <h3 className="font-medium">New business concept</h3>
          <ConceptFieldInputs
            idPrefix="new-concept"
            fields={fields}
            directory={directory}
            disabled={locked}
            autoFocus
            onChange={onChange}
          />
          <div className="flex gap-2">
            <Button type="submit" size="sm" disabled={locked}>
              {locked ? "Saving…" : "Add concept"}
            </Button>
            <Button
              type="button"
              size="sm"
              variant="outline"
              disabled={locked}
              onClick={onCancel}
            >
              Cancel
            </Button>
          </div>
        </form>
      ) : (
        <Button
          size="sm"
          variant="outline"
          className="gap-2"
          disabled={locked}
          onClick={onOpen}
        >
          <Plus className="size-4" />
          Add business concept
        </Button>
      )}
      {message}
    </div>
  );
}
