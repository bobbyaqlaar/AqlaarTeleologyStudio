"use client";

import { Plus, Trash2 } from "lucide-react";
import type { EnterpriseFunction, TeleologyObjective } from "@/lib/types";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";

interface ObjectivesEditorProps {
  objectives: TeleologyObjective[];
  enterpriseFunctions: EnterpriseFunction[];
  disabled: boolean;
  onChange: (next: TeleologyObjective[]) => void;
}

function newObjective(): TeleologyObjective {
  return {
    id: `obj-${crypto.randomUUID().slice(0, 8)}`,
    statement: "",
    kpi: "",
    currentValue: "",
    targetValue: "",
    horizon: "",
    ownerFunctionId: null,
  };
}

/** Workshop capture of measurable Target State objectives (PB-090). */
export function ObjectivesEditor({
  objectives,
  enterpriseFunctions,
  disabled,
  onChange,
}: ObjectivesEditorProps): React.ReactNode {
  const updateAt = (
    index: number,
    patch: Partial<TeleologyObjective>,
  ): void => {
    onChange(
      objectives.map((item, i) => (i === index ? { ...item, ...patch } : item)),
    );
  };

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between gap-2">
        <div>
          <p className="text-sm font-medium">Objectives</p>
          <p className="text-xs text-muted-foreground">
            Outcomes with measure, current, target, horizon, and owner.
          </p>
        </div>
        {disabled ? null : (
          <Button
            type="button"
            size="sm"
            variant="outline"
            className="gap-1.5"
            onClick={() => onChange([...objectives, newObjective()])}
          >
            <Plus className="size-4" />
            Add objective
          </Button>
        )}
      </div>

      {objectives.length === 0 ? (
        <p className="rounded-md border border-dashed border-border p-3 text-sm text-muted-foreground">
          No objectives yet — add measurable outcomes stakeholders will commit
          to.
        </p>
      ) : null}

      <div className="space-y-3">
        {objectives.map((objective, index) => (
          <div
            key={objective.id}
            className="space-y-3 rounded-md border border-border bg-muted/20 p-3"
          >
            <div className="flex items-start justify-between gap-2">
              <div className="flex-1 space-y-2">
                <Label htmlFor={`${objective.id}-statement`}>Statement</Label>
                <Input
                  id={`${objective.id}-statement`}
                  value={objective.statement}
                  disabled={disabled}
                  placeholder="What outcome are we targeting?"
                  onChange={(event) =>
                    updateAt(index, { statement: event.target.value })
                  }
                />
              </div>
              {disabled ? null : (
                <Button
                  type="button"
                  size="icon-sm"
                  variant="ghost"
                  aria-label="Remove objective"
                  onClick={() =>
                    onChange(objectives.filter((_, i) => i !== index))
                  }
                >
                  <Trash2 className="size-4" />
                </Button>
              )}
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              <div className="space-y-2">
                <Label htmlFor={`${objective.id}-kpi`}>Measure (KPI)</Label>
                <Input
                  id={`${objective.id}-kpi`}
                  value={objective.kpi ?? ""}
                  disabled={disabled}
                  placeholder="e.g. calendar days"
                  onChange={(event) =>
                    updateAt(index, { kpi: event.target.value })
                  }
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor={`${objective.id}-horizon`}>Horizon</Label>
                <Input
                  id={`${objective.id}-horizon`}
                  value={objective.horizon ?? ""}
                  disabled={disabled}
                  placeholder="e.g. 90 days / Q2"
                  onChange={(event) =>
                    updateAt(index, { horizon: event.target.value })
                  }
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor={`${objective.id}-current`}>Current</Label>
                <Input
                  id={`${objective.id}-current`}
                  value={objective.currentValue ?? ""}
                  disabled={disabled}
                  placeholder="Today"
                  onChange={(event) =>
                    updateAt(index, { currentValue: event.target.value })
                  }
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor={`${objective.id}-target`}>Target</Label>
                <Input
                  id={`${objective.id}-target`}
                  value={objective.targetValue ?? ""}
                  disabled={disabled}
                  placeholder="Commit to"
                  onChange={(event) =>
                    updateAt(index, { targetValue: event.target.value })
                  }
                />
              </div>
            </div>

            <div className="space-y-2">
              <Label htmlFor={`${objective.id}-owner`}>Owner function</Label>
              <Select
                value={objective.ownerFunctionId ?? "unset"}
                disabled={disabled}
                onValueChange={(value) =>
                  updateAt(index, {
                    ownerFunctionId:
                      !value || value === "unset" ? null : value,
                  })
                }
              >
                <SelectTrigger id={`${objective.id}-owner`}>
                  <SelectValue placeholder="Not assigned" />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="unset">Not assigned</SelectItem>
                  {enterpriseFunctions.map((fn) => (
                    <SelectItem key={fn.id} value={fn.id}>
                      {fn.label}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
