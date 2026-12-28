"use client";

import { useEffect, useRef } from "react";
import { ShaclViolationsPanel } from "@/components/ontology/shacl-violations-panel";
import { StatusBanner } from "@/components/shared/status-banner";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import type { ConceptFields } from "@/lib/ontology/concept-form";
import type { EnterpriseFunction, ShaclViolation } from "@/lib/types";

const UNASSIGNED = "unset";

interface ConceptFieldInputsProps {
  idPrefix: string;
  fields: ConceptFields;
  directory: EnterpriseFunction[];
  disabled: boolean;
  autoFocus?: boolean;
  onChange: (fields: ConceptFields) => void;
}

/** Name and owning function, for a new concept and for a stored one. */
export function ConceptFieldInputs({
  idPrefix,
  fields,
  directory,
  disabled,
  autoFocus,
  onChange,
}: ConceptFieldInputsProps): React.ReactNode {
  const ownerLabel = (id: string): string =>
    directory.find((unit) => unit.id === id)?.label ?? id;

  return (
    <>
      <div className="space-y-2">
        <Label htmlFor={`${idPrefix}-name`}>Name</Label>
        <Input
          id={`${idPrefix}-name`}
          autoFocus={autoFocus}
          value={fields.label}
          onChange={(event) => onChange({ ...fields, label: event.target.value })}
          disabled={disabled}
        />
      </div>

      <div className="space-y-2">
        <Label htmlFor={`${idPrefix}-owner`}>Owning function</Label>
        <Select
          value={fields.functionUnit || UNASSIGNED}
          onValueChange={(value) =>
            onChange({
              ...fields,
              functionUnit: value && value !== UNASSIGNED ? value : "",
            })
          }
          disabled={disabled}
        >
          <SelectTrigger id={`${idPrefix}-owner`}>
            <SelectValue>
              {fields.functionUnit
                ? ownerLabel(fields.functionUnit)
                : "Not assigned"}
            </SelectValue>
          </SelectTrigger>
          <SelectContent>
            <SelectItem value={UNASSIGNED}>Not assigned</SelectItem>
            {directory.map((unit) => (
              <SelectItem key={unit.id} value={unit.id}>
                {unit.label}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>
    </>
  );
}

/** The answer to the last button clicked in one of the two concept forms. */
export interface ConceptAnswer {
  place: "add" | "concept";
  variant: "success" | "warning" | "error";
  title?: string;
  message: string;
  violations: ShaclViolation[];
}

export function ConceptAnswerView({
  answer,
}: {
  answer: ConceptAnswer;
}): React.ReactNode {
  // It can be off the screen, below a long concept or on a phone.
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    box.current?.scrollIntoView({ block: "nearest" });
  }, [answer]);

  return (
    <div ref={box} className="space-y-3">
      <StatusBanner
        variant={answer.variant}
        title={answer.title}
        message={answer.message}
      />
      <ShaclViolationsPanel violations={answer.violations} />
    </div>
  );
}
