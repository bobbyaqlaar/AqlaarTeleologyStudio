"use client";

import { Link2 } from "lucide-react";
import { EFFECTS } from "@/lib/initiatives/initiative-form";
import { streamShortLabel } from "@/lib/constants/value-streams";
import type { StreamDisplayInfo } from "@/lib/process/current-flow-model";
import type { Initiative } from "@/lib/types";
import { cn } from "@/lib/utils";

interface InitiativeLinkageProps {
  initiative: Initiative | null;
  streamDisplays?: StreamDisplayInfo[];
  streamOrder?: string[];
}

function streamIndex(id: string, order: string[]): number {
  const index = order.indexOf(id);
  return index === -1 ? order.length : index;
}

/** Cross-stream linkage: one column per process this initiative touches. */
export function InitiativeLinkage({
  initiative,
  streamDisplays,
  streamOrder,
}: InitiativeLinkageProps): React.ReactNode {
  if (!initiative) {
    return (
      <div className="rounded-lg border border-dashed border-border bg-card p-6 text-sm text-muted-foreground">
        Select an initiative to see how it links the processes together.
      </div>
    );
  }

  const displayById = new Map(
    (streamDisplays ?? []).map((item) => [item.id, item]),
  );
  const order = streamOrder ?? [];
  const orderedLinks = [...initiative.streamLinks].sort(
    (a, b) =>
      streamIndex(a.streamType, order) - streamIndex(b.streamType, order),
  );

  return (
    <div className="space-y-3 rounded-lg border border-border bg-card p-4">
      <div>
        <p className="font-medium">{initiative.name}</p>
        <p className="text-xs text-muted-foreground">
          How this initiative connects {orderedLinks.length}{" "}
          {orderedLinks.length === 1 ? "process" : "processes"}
        </p>
      </div>

      <div className="relative">
        {orderedLinks.length > 1 ? (
          <div
            className="absolute left-0 right-0 top-10 hidden h-0.5 bg-primary/40 lg:block"
            aria-hidden
          />
        ) : null}
        <div
          className={cn(
            "grid gap-3",
            orderedLinks.length >= 3
              ? "lg:grid-cols-3"
              : orderedLinks.length === 2
                ? "lg:grid-cols-2"
                : "lg:grid-cols-1",
          )}
        >
          {orderedLinks.map((link) => {
            const display = displayById.get(link.streamType);
            const short =
              display?.shortLabel ?? streamShortLabel(link.streamType);
            const label = display?.label ?? short;
            return (
              <div
                key={link.streamType}
                className="relative rounded-lg border border-primary/30 bg-primary/[0.03]"
              >
                <div className="flex items-center gap-2 border-b border-primary/20 px-3 py-2">
                  <span className="flex size-6 items-center justify-center rounded-md bg-primary/15 text-xs font-semibold text-primary">
                    {short.slice(0, 3)}
                  </span>
                  <div className="min-w-0">
                    <p className="truncate text-sm font-medium">{label}</p>
                    <p className="truncate text-xs text-muted-foreground">
                      {link.role}
                    </p>
                  </div>
                  <Link2 className="ml-auto size-3.5 shrink-0 text-primary/60" />
                </div>
                <div className="space-y-1.5 p-3">
                  {link.stepNames.length > 0 ? (
                    <div className="flex flex-wrap gap-1">
                      {link.stepNames.map((name) => (
                        <span
                          key={name}
                          className="rounded-full border border-border bg-card px-2 py-0.5 text-xs"
                        >
                          {name}
                        </span>
                      ))}
                    </div>
                  ) : null}
                  {link.classLabels.length > 0 ? (
                    <div className="flex flex-wrap gap-1">
                      {link.classLabels.map((labelText) => (
                        <span
                          key={labelText}
                          className="rounded-full border border-border bg-card px-2 py-0.5 text-xs text-muted-foreground"
                        >
                          {labelText}
                        </span>
                      ))}
                    </div>
                  ) : null}
                  {link.stepNames.length === 0 &&
                  link.classLabels.length === 0 ? (
                    <p className="text-xs text-muted-foreground">
                      No specific artefacts named.
                    </p>
                  ) : null}
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {EFFECTS.map(({ id, label }) => (
        <NamedList
          key={id}
          title={label}
          items={initiative.applications
            .filter((item) => item.effect === id)
            .map(({ name, note }) => (note ? `${name}: ${note}` : name))}
        />
      ))}
      <NamedList title="Consolidates" items={initiative.consolidates} />
    </div>
  );
}

function NamedList({
  title,
  items,
}: {
  title: string;
  items: string[];
}): React.ReactNode {
  if (items.length === 0) {
    return null;
  }
  return (
    <div>
      <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
        {title}
      </p>
      <ul aria-label={title} className="mt-1 space-y-1">
        {items.map((item) => (
          <li
            key={item}
            className="rounded-md border border-border bg-muted/10 px-2.5 py-1.5 text-xs break-words"
          >
            {item}
          </li>
        ))}
      </ul>
    </div>
  );
}
