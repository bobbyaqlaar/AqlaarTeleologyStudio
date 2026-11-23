"use client";

import { useState } from "react";
import { AlertTriangle, ChevronDown, ChevronRight, Sparkles } from "lucide-react";
import type { AiGapSuggestion } from "@/lib/types";
import { cn } from "@/lib/utils";

interface GapSuggestionsDrawerProps {
  suggestions: AiGapSuggestion[];
  loading: boolean;
  onSelectElement?: (elementId: string) => void;
  /** Collapse by default so BPMN canvas stays dominant. */
  collapsible?: boolean;
  defaultOpen?: boolean;
}

export function GapSuggestionsDrawer({
  suggestions,
  loading,
  onSelectElement,
  collapsible = false,
  defaultOpen = false,
}: GapSuggestionsDrawerProps): React.ReactNode {
  const [open, setOpen] = useState(!collapsible || defaultOpen);
  const warningCount = suggestions.filter(
    (item) => item.severity === "warning",
  ).length;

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
          {suggestions.length === 0 && !loading ? (
            <p className="text-sm text-muted-foreground">
              Edit the process map to receive live gap suggestions.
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
