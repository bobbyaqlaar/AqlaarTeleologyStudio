"use client";

import { AlertTriangle } from "lucide-react";
import { TechnicalDetails } from "@/components/ontology/technical-details";
import type { ShaclViolation } from "@/lib/types";

interface ShaclViolationsPanelProps {
  violations: ShaclViolation[];
}

export function ShaclViolationsPanel({
  violations,
}: ShaclViolationsPanelProps): React.ReactNode {
  if (violations.length === 0) {
    return null;
  }

  return (
    <div className="space-y-3 rounded-lg border border-status-warning-border bg-status-warning-surface p-4">
      <div className="flex items-start gap-2">
        <AlertTriangle className="mt-0.5 size-4 text-status-warning-foreground" />
        <div>
          <p className="text-sm font-medium text-status-warning-foreground">
            Data model issues
          </p>
          <p className="text-xs text-muted-foreground">
            {violations.length} issue{violations.length === 1 ? "" : "s"} found —
            fix before continuing.
          </p>
        </div>
      </div>

      <div className="space-y-2">
        {violations.map((violation, index) => (
          <div
            key={`${violation.focus}-${violation.path}-${index}`}
            className="space-y-2 rounded-md border border-status-warning-border/60 bg-background/70 p-3"
          >
            <div className="flex items-start justify-between gap-2">
              <p className="text-sm font-medium">{violation.message}</p>
              <span className="rounded-full border border-status-warning-border bg-status-warning-surface px-2 py-0.5 text-[10px] font-medium uppercase tracking-wide text-status-warning-foreground">
                {violation.severity}
              </span>
            </div>
            <TechnicalDetails summary="Technical details (RDF paths)">
              <dl className="grid gap-1 text-xs text-muted-foreground">
                <div>
                  <dt className="inline font-medium text-foreground">Focus:</dt>{" "}
                  <dd className="inline break-all font-mono">{violation.focus}</dd>
                </div>
                <div>
                  <dt className="inline font-medium text-foreground">Path:</dt>{" "}
                  <dd className="inline break-all font-mono">{violation.path}</dd>
                </div>
              </dl>
            </TechnicalDetails>
          </div>
        ))}
      </div>
    </div>
  );
}
