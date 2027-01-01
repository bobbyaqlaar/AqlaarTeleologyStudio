"use client";

import { Check, Pencil, Undo2, X } from "lucide-react";
import {
  resolveFunctionDisplay,
  type StreamDisplayInfo,
} from "@/lib/process/current-flow-model";
import { streamShortLabel } from "@/lib/constants/value-streams";
import type {
  EnterpriseFunction,
  FunctionalUnit,
  Initiative,
  InitiativeHorizon,
  OrgTheme,
  SolutionStatus,
} from "@/lib/types";
import { EFFECTS } from "@/lib/initiatives/initiative-form";
import { ORG_THEME_MAP } from "@/lib/constants/org-themes";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

const HORIZON_META: Record<
  InitiativeHorizon,
  { label: string; className: string }
> = {
  now: {
    label: "Now",
    className: "bg-status-warning-surface text-status-warning-foreground",
  },
  next: { label: "Next", className: "bg-primary/10 text-primary" },
  later: {
    label: "Later",
    className: "bg-muted text-muted-foreground",
  },
};

/**
 * The way back a card offers once it has left draft. Keyed on
 * `Exclude<SolutionStatus, "draft">` so a fourth status does not compile until
 * it names its own control — the alternative is a card with no move on it,
 * which is exactly the F6 defect this replaces.
 */
const RETURN_LABEL: Record<Exclude<SolutionStatus, "draft">, string> = {
  accepted: "Return to draft",
  dismissed: "Restore",
};

function sourceLabel({ source, editedByPerson }: Initiative): string {
  if (source === "manual") {
    return "Written by hand";
  }
  const from = source === "heuristic" ? "From alignment scores" : "AI draft";
  return editedByPerson ? `${from}, edited` : from;
}

interface InitiativeCardProps {
  initiative: Initiative;
  selected: boolean;
  canEdit: boolean;
  busy: boolean;
  streamDisplays?: StreamDisplayInfo[];
  enterpriseFunctions?: EnterpriseFunction[];
  functionUnits?: FunctionalUnit[];
  /** The answer to a save made on this initiative. */
  message: React.ReactNode;
  onSelect: (initiative: Initiative) => void;
  onEdit: (initiative: Initiative) => void;
  onAccept: (initiative: Initiative) => void;
  onDismiss: (initiative: Initiative) => void;
  onRestore: (initiative: Initiative) => void;
}

export function InitiativeCard({
  initiative,
  selected,
  canEdit,
  busy,
  streamDisplays,
  enterpriseFunctions,
  functionUnits,
  message,
  onSelect,
  onEdit,
  onAccept,
  onDismiss,
  onRestore,
}: InitiativeCardProps): React.ReactNode {
  const horizon = HORIZON_META[initiative.horizon];
  const displayById = new Map(
    (streamDisplays ?? []).map((item) => [item.id, item]),
  );

  return (
    <div
      className={cn(
        "cursor-pointer space-y-3 rounded-lg border border-border bg-card p-4 transition-colors hover:bg-muted/10",
        selected && "border-primary/50 bg-primary/[0.03]",
        initiative.status === "accepted" && "border-status-success-border",
        initiative.status === "dismissed" && "opacity-50",
      )}
      onClick={() => onSelect(initiative)}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="space-y-1">
          <p className="font-medium leading-snug">{initiative.name}</p>
          <div className="flex flex-wrap items-center gap-1.5">
            <span
              className={cn(
                "rounded-full px-2 py-0.5 text-xs font-medium",
                horizon.className,
              )}
            >
              {horizon.label}
            </span>
            <span className="text-xs text-muted-foreground">
              {sourceLabel(initiative)}
            </span>
            {initiative.streams.map((streamType) => (
              <span
                key={streamType}
                className="rounded-full border border-border px-2 py-0.5 text-xs font-medium"
              >
                {displayById.get(streamType)?.shortLabel ??
                  streamShortLabel(streamType)}
              </span>
            ))}
          </div>
        </div>
        {initiative.status !== "draft" ? (
          <Badge
            variant={initiative.status === "accepted" ? "default" : "secondary"}
            className="capitalize"
          >
            {initiative.status}
          </Badge>
        ) : null}
      </div>

      <p className="text-sm text-muted-foreground">{initiative.narrative}</p>

      {initiative.functionUnits.length > 0 ? (
        <div className="flex flex-wrap gap-1">
          {initiative.functionUnits.map((unit) => {
            const meta = resolveFunctionDisplay(
              unit,
              enterpriseFunctions,
              functionUnits,
            );
            if (!meta) {
              return null;
            }
            return (
              <span
                key={unit}
                className="flex items-center gap-1 rounded-full bg-muted/40 px-2 py-0.5 text-xs"
              >
                <span
                  className={cn("size-1.5 rounded-full", meta.dotClass)}
                  aria-hidden
                />
                {meta.label}
              </span>
            );
          })}
        </div>
      ) : null}

      {initiative.applications.length > 0 ? (
        <div className="space-y-1 border-t border-border/70 pt-2">
          {EFFECTS.map(({ id, label }) => {
            const names = initiative.applications
              .filter((item) => item.effect === id)
              .map((item) => item.name);
            return names.length > 0 ? (
              <p
                key={id}
                className="text-xs break-words text-muted-foreground"
              >
                <span className="font-medium text-foreground">{label}:</span>{" "}
                {names.join(", ")}
              </p>
            ) : null;
          })}
        </div>
      ) : null}

      {Object.entries(initiative.orgImpact).filter(([, value]) => value)
        .length > 0 ? (
        <div className="space-y-1 border-t border-border/70 pt-2">
          {Object.entries(initiative.orgImpact).map(([theme, value]) =>
            value ? (
              <p key={theme} className="text-xs text-muted-foreground">
                <span className="font-medium text-foreground">
                  {ORG_THEME_MAP[theme as OrgTheme]?.shortLabel ?? theme}:
                </span>{" "}
                {value}
              </p>
            ) : null,
          )}
        </div>
      ) : null}

      {canEdit ? (
        <div
          className="flex gap-2 border-t border-border/70 pt-3"
          onClick={(event) => event.stopPropagation()}
        >
          {initiative.status === "draft" ? (
            <>
              <Button
                size="sm"
                className="gap-1.5"
                disabled={busy}
                onClick={() => onAccept(initiative)}
              >
                <Check className="size-4" />
                Accept
              </Button>
              <Button
                size="sm"
                variant="outline"
                className="gap-1.5"
                disabled={busy}
                onClick={() => onDismiss(initiative)}
              >
                <X className="size-4" />
                Dismiss
              </Button>
              <Button
                size="sm"
                variant="ghost"
                className="gap-1.5"
                disabled={busy}
                aria-label={`Edit ${initiative.name}`}
                onClick={() => onEdit(initiative)}
              >
                <Pencil className="size-4" />
                Edit
              </Button>
            </>
          ) : (
            <Button
              size="sm"
              variant="outline"
              className="gap-1.5"
              disabled={busy}
              onClick={() => onRestore(initiative)}
            >
              <Undo2 className="size-4" />
              {RETURN_LABEL[initiative.status]}
            </Button>
          )}
        </div>
      ) : null}
      {message}
    </div>
  );
}
