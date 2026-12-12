"use client";

import { useState } from "react";
import { AlertTriangle, ChevronDown, ChevronRight, Sparkles } from "lucide-react";
import {
  GAP_MODEL_UNAVAILABLE_BADGE,
  GAP_MODEL_UNAVAILABLE_NOTE,
  describeGapAnalysis,
} from "@/lib/ai/model-source";
import type { AiGapSuggestion } from "@/lib/types";
import { cn } from "@/lib/utils";

interface GapSuggestionsDrawerProps {
  suggestions: AiGapSuggestion[];
  loading: boolean;
  /** The analysis reply's `source`; null until one returns (PB-133). */
  modelSource?: string | null;
  onSelectElement?: (elementId: string) => void;
  /** Collapse by default so BPMN canvas stays dominant. */
  collapsible?: boolean;
  defaultOpen?: boolean;
}

export function GapSuggestionsDrawer({
  suggestions,
  loading,
  modelSource = null,
  onSelectElement,
  collapsible = false,
  defaultOpen = false,
}: GapSuggestionsDrawerProps): React.ReactNode {
  const [open, setOpen] = useState(!collapsible || defaultOpen);
  const warningCount = suggestions.filter(
    (item) => item.severity === "warning",
  ).length;
  const analysis = describeGapAnalysis(modelSource);
  const unavailableBadge = analysis.unavailable
    ? `${GAP_MODEL_UNAVAILABLE_BADGE} · `
    : "";

  return (
    <div className="rounded-lg border border-border bg-card">
      {collapsible ? (
        <button
          type="button"
          className="flex w-full items-center gap-2 border-b border-border px-4 py-3 text-left"
          onClick={() => setOpen((current) => !current)}
          aria-expanded={open}
        >
          {open ? (
            <ChevronDown className="size-4 text-muted-foreground" />
          ) : (
            <ChevronRight className="size-4 text-muted-foreground" />
          )}
          <Sparkles className="size-4 text-primary" />
          <p className="text-sm font-medium">AI gap analysis</p>
          {loading ? (
            <span className="text-xs text-muted-foreground">Analyzing…</span>
          ) : (
            <span className="ml-auto text-xs text-muted-foreground">
              {unavailableBadge}
              {warningCount > 0
                ? `${warningCount} warning${warningCount === 1 ? "" : "s"}`
                : `${suggestions.length} note${suggestions.length === 1 ? "" : "s"}`}
            </span>
          )}
        </button>
      ) : (
        <div className="flex items-center gap-2 border-b border-border px-4 py-3">
          <Sparkles className="size-4 text-primary" />
          <p className="text-sm font-medium">AI gap analysis</p>
          {loading ? (
            <span className="text-xs text-muted-foreground">Analyzing…</span>
          ) : null}
        </div>
      )}
      {open ? (
        <div className="max-h-40 space-y-2 overflow-auto p-3">
          {analysis.unavailable ? (
            <p
              role="status"
              className="rounded-md border border-status-warning-border bg-status-warning-surface px-3 py-2 text-sm text-status-warning-foreground"
            >
              {GAP_MODEL_UNAVAILABLE_NOTE}
            </p>
          ) : null}
          {suggestions.length === 0 && !loading ? (
            <p className="text-sm text-muted-foreground">
              {analysis.emptyText}
            </p>
          ) : (
            suggestions.map((suggestion) => (
              <button
                key={suggestion.id}
                type="button"
                disabled={!suggestion.elementId || !onSelectElement}
                onClick={() =>
                  suggestion.elementId &&
                  onSelectElement?.(suggestion.elementId)
                }
                className={cn(
                  "flex w-full items-start gap-2 rounded-md border px-3 py-2 text-left text-sm transition-colors",
                  suggestion.severity === "warning"
                    ? "border-status-warning-border bg-status-warning-surface"
                    : "border-border bg-muted/20",
                  suggestion.elementId && "hover:bg-muted/40",
                )}
              >
                {suggestion.severity === "warning" ? (
                  <AlertTriangle className="mt-0.5 size-4 shrink-0 text-status-warning-foreground" />
                ) : (
                  <Sparkles className="mt-0.5 size-4 shrink-0 text-primary" />
                )}
                <span>{suggestion.message}</span>
              </button>
            ))
          )}
        </div>
      ) : null}
    </div>
  );
}
