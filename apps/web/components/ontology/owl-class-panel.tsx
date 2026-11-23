"use client";

import { useEffect, useState } from "react";
import { TechnicalDetails } from "@/components/ontology/technical-details";
import { resolveEnterpriseFunctions } from "@/lib/constants/function-units";
import type {
  EnterpriseFunction,
  FunctionalUnit,
  OwlClass,
} from "@/lib/types";
import { Label } from "@/components/ui/label";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Button } from "@/components/ui/button";

interface OwlClassPanelProps {
  owlClass: OwlClass | null;
  canEdit: boolean;
  saving: boolean;
  enterpriseFunctions?: EnterpriseFunction[];
  functionUnits?: FunctionalUnit[];
  onSave: (updates: { label: string; functionUnit?: string }) => void;
}

export function OwlClassPanel({
  owlClass,
  canEdit,
  saving,
  enterpriseFunctions,
  functionUnits,
  onSave,
}: OwlClassPanelProps): React.ReactNode {
  const [label, setLabel] = useState("");
  const [functionUnit, setFunctionUnit] = useState<string>("unset");
  const directory = resolveEnterpriseFunctions(
    enterpriseFunctions,
    functionUnits,
  );

  useEffect(() => {
    if (!owlClass) {
      return;
    }
    const timer = window.setTimeout(() => {
      setLabel(owlClass.label);
      setFunctionUnit(owlClass.functionUnit ?? "unset");
    }, 0);
    return () => window.clearTimeout(timer);
  }, [owlClass]);

  if (!owlClass) {
    return (
      <div className="rounded-lg border border-dashed border-border p-4 text-sm text-muted-foreground">
        Select a business concept on the graph or list to edit it.
      </div>
    );
  }

  return (
    <div className="space-y-4 rounded-lg border border-border bg-card p-4">
      <div>
        <p className="text-xs uppercase tracking-wide text-muted-foreground">
          Business concept
        </p>
        <p className="mt-1 font-medium">{owlClass.label}</p>
      </div>

      <div className="space-y-2">
        <Label htmlFor="label">Name</Label>
        <Input
          id="label"
          value={label}
          onChange={(event) => setLabel(event.target.value)}
          disabled={!canEdit}
        />
      </div>

      <div className="space-y-2">
        <Label htmlFor="functionUnit">Owning function</Label>
        <Select
          value={functionUnit}
          onValueChange={(value) => setFunctionUnit(value ?? "unset")}
          disabled={!canEdit}
        >
          <SelectTrigger id="functionUnit">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="unset">Not assigned</SelectItem>
            {directory.map((unit) => (
              <SelectItem key={unit.id} value={unit.id}>
                {unit.label}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>

      {canEdit ? (
        <Button
          size="sm"
          disabled={saving || !label.trim()}
          onClick={() =>
            onSave({
              label: label.trim(),
              functionUnit:
                functionUnit === "unset" ? undefined : functionUnit,
            })
          }
        >
          {saving ? "Saving…" : "Save concept"}
        </Button>
      ) : null}

      <TechnicalDetails summary="Technical details (concept URI)">
        <p className="break-all font-mono text-[10px] text-muted-foreground">
          {owlClass.uri}
        </p>
      </TechnicalDetails>
    </div>
  );
}
