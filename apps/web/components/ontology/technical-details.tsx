"use client";

import { useState } from "react";
import { ChevronDown, ChevronRight } from "lucide-react";
import { cn } from "@/lib/utils";

interface TechnicalDetailsProps {
  children: React.ReactNode;
  summary?: string;
  defaultOpen?: boolean;
  className?: string;
}

/** Collapsed disclosure for Fuseki/OWL/SHACL internals — workshop stays plain English. */
export function TechnicalDetails({
  children,
  summary = "Technical details",
  defaultOpen = false,
  className,
}: TechnicalDetailsProps): React.ReactNode {
  const [open, setOpen] = useState(defaultOpen);

  return (
    <div
      data-slot="technical-details"
      className={cn("rounded-lg border border-border bg-muted/20", className)}
    >
      <button
        type="button"
        className="flex w-full items-center gap-2 px-3 py-2 text-left text-xs font-medium text-muted-foreground"
        onClick={() => setOpen((current) => !current)}
        aria-expanded={open}
      >
        {open ? (
          <ChevronDown className="size-3.5" aria-hidden />
        ) : (
          <ChevronRight className="size-3.5" aria-hidden />
        )}
        {summary}
      </button>
      {open ? <div className="space-y-2 border-t border-border p-3">{children}</div> : null}
    </div>
  );
}
