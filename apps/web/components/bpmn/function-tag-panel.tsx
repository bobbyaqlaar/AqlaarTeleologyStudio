"use client";

import { Sparkles } from "lucide-react";
import {
  resolveEnterpriseFunctions,
} from "@/lib/constants/function-units";
import { resolveFunctionDisplay } from "@/lib/process/current-flow-model";
import type {
  AiTagSuggestion,
  EnterpriseFunction,
  FunctionalUnit,
} from "@/lib/types";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Badge } from "@/components/ui/badge";

interface FunctionTagPanelProps {
  elementId: string | null;
  elementName: string | null;
  elementType: string | null;
  functionUnit?: string;
  availableUnits?: FunctionalUnit[];
  enterpriseFunctions?: EnterpriseFunction[];
  aiSuggestion?: AiTagSuggestion | null;
  /** The names of the applications the suggestion still has. */
  suggestedApplications?: string[];
  canEdit: boolean;
  onAssign: (functionUnit: string | undefined) => void;
  onAcceptSuggestion?: () => void;
  onDismissSuggestion?: () => void;
}

export function FunctionTagPanel({
  elementId,
  elementName,
  elementType,
  functionUnit,
  availableUnits,
  enterpriseFunctions,
  aiSuggestion,
  suggestedApplications = [],
  canEdit,
  onAssign,
  onAcceptSuggestion,
  onDismissSuggestion,
}: FunctionTagPanelProps): React.ReactNode {
  const unitOptions = resolveEnterpriseFunctions(
    enterpriseFunctions,
    availableUnits,
  );
  if (!elementId) {
    return (
      <div className="rounded-lg border border-dashed border-border p-4 text-sm text-muted-foreground">
        Select a process step on the canvas to assign a function unit.
      </div>
    );
  }

  const isTask = elementType?.includes("Task");
  const unitMeta = resolveFunctionDisplay(functionUnit, unitOptions);
  const suggestedUnit = resolveFunctionDisplay(
    aiSuggestion?.functionUnit,
    unitOptions,
  );

  return (
    <div className="space-y-4 rounded-lg border border-border bg-card p-4">
      <div>
        <p className="text-xs uppercase tracking-wide text-muted-foreground">
          Selected step
        </p>
        <p className="mt-1 font-medium">{elementName ?? elementId}</p>
        <p className="font-mono text-xs text-muted-foreground">{elementId}</p>
      </div>

      {isTask && aiSuggestion && canEdit ? (
        <div className="space-y-3 rounded-md border border-primary/30 bg-primary/5 p-3">
          <div className="flex items-center gap-2 text-xs font-medium text-primary">
            <Sparkles className="size-3.5" />
            AI tag suggestion
          </div>
          <div className="space-y-1 text-sm">
            <p>
              <span className="text-muted-foreground">Function: </span>
              {suggestedUnit?.label ?? aiSuggestion.functionUnit}
            </p>
            {suggestedApplications.length > 0 ? (
              <p>
                <span className="text-muted-foreground">Applications: </span>
                {suggestedApplications.join(", ")}
              </p>
            ) : null}
            {aiSuggestion.rationale ? (
              <p className="text-xs text-muted-foreground">
                {aiSuggestion.rationale}
              </p>
            ) : null}
          </div>
          <div className="flex gap-2">
            <Button size="sm" onClick={() => onAcceptSuggestion?.()}>
              Accept
            </Button>
            <Button
              size="sm"
              variant="outline"
              onClick={() => onDismissSuggestion?.()}
            >
              Dismiss
            </Button>
          </div>
        </div>
      ) : null}

      {isTask ? (
        <div className="space-y-2">
          <Label htmlFor="function-unit">Function unit</Label>
          {canEdit ? (
            <Select
              value={functionUnit ?? "unset"}
              onValueChange={(value) =>
                onAssign(
                  !value || value === "unset" ? undefined : value,
                )
              }
            >
              <SelectTrigger id="function-unit" className="w-full">
                <SelectValue placeholder="Select function" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="unset">Not assigned</SelectItem>
                {unitOptions.map((unit) => (
                  <SelectItem key={unit.id} value={unit.id}>
                    {unit.label}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          ) : (
            <Badge variant={unitMeta ? "default" : "secondary"}>
              {unitMeta?.label ?? "Not assigned"}
            </Badge>
          )}
          {unitMeta ? (
            <div className="flex items-center gap-2 text-xs">
              <span
                className={cn("size-2.5 rounded-full", unitMeta.dotClass)}
                aria-hidden
              />
              <span>{unitMeta.label}</span>
              {unitMeta.standardLabel ? (
                <span className="text-muted-foreground">
                  · was {unitMeta.standardLabel}
                </span>
              ) : null}
            </div>
          ) : (
            <p className="text-xs text-status-warning-foreground">
              Required before save and stakeholder review.
            </p>
          )}
        </div>
      ) : (
        <p className="text-sm text-muted-foreground">
          Function units apply to tasks only.
        </p>
      )}
    </div>
  );
}
