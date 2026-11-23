"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Badge } from "@/components/ui/badge";
import { buttonVariants } from "@/components/ui/button";
import {
  VALUE_STREAM_META,
  parseValueStreamId,
} from "@/lib/constants/value-streams";
import type { StreamDisplayInfo } from "@/lib/process/current-flow-model";
import { cn } from "@/lib/utils";

interface StreamTabsProps {
  engagementId: string;
  loadedStreams: string[];
  activeStream: string;
  /** Optional rich metadata (client labels + copied/custom provenance). */
  streamDisplays?: StreamDisplayInfo[];
}

type StreamTabMode = "stream" | "process" | "ontology";

function resolveMode(pathname: string): StreamTabMode {
  if (pathname.endsWith("/ontology")) {
    return "ontology";
  }
  if (pathname.endsWith("/process")) {
    return "process";
  }
  return "stream";
}

function fallbackShortLabel(streamId: string): string {
  const canonical = parseValueStreamId(streamId);
  if (canonical) {
    return VALUE_STREAM_META[canonical].shortLabel;
  }
  return streamId
    .replace(/^custom-/, "")
    .split(/[-_]+/)
    .filter(Boolean)
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(" ");
}

/** Route-mode process switcher across active Step 1 processes (native, copied, custom). */
export function StreamTabs({
  engagementId,
  loadedStreams,
  activeStream,
  streamDisplays,
}: StreamTabsProps): React.ReactNode {
  const pathname = usePathname();
  const mode = resolveMode(pathname);
  const displayById = new Map(
    (streamDisplays ?? []).map((item) => [item.id, item]),
  );

  return (
    <div
      className="flex flex-wrap items-center gap-2"
      role="navigation"
      aria-label="Processes in scope"
    >
      {loadedStreams.map((streamId) => {
        const display = displayById.get(streamId);
        const label = display?.shortLabel ?? fallbackShortLabel(streamId);
        const href =
          mode === "process"
            ? `/engagements/${engagementId}/streams/${streamId}/process`
            : mode === "ontology"
              ? `/engagements/${engagementId}/streams/${streamId}/ontology`
              : `/engagements/${engagementId}/streams/${streamId}`;
        const active = streamId === activeStream;

        return (
          <Link
            key={streamId}
            href={href}
            aria-current={active ? "page" : undefined}
            title={display ? `${display.label} · ${display.provenanceLabel}` : label}
            className={cn(
              buttonVariants({
                variant: active ? "default" : "outline",
                size: "sm",
              }),
              "gap-1.5",
            )}
          >
            <span>{label}</span>
            {display?.origin === "copied" ? (
              <Badge
                variant="outline"
                className={cn(
                  "px-1.5 py-0 text-[10px]",
                  active
                    ? "border-primary-foreground/40 text-primary-foreground"
                    : "border-wizard-copied-border bg-wizard-copied-surface text-wizard-copied-foreground",
                )}
              >
                Copied
              </Badge>
            ) : display?.origin === "custom" ? (
              <Badge
                variant="outline"
                className={cn(
                  "px-1.5 py-0 text-[10px]",
                  active
                    ? "border-primary-foreground/40 text-primary-foreground"
                    : "border-border bg-muted text-muted-foreground",
                )}
              >
                Custom
              </Badge>
            ) : null}
          </Link>
        );
      })}
    </div>
  );
}
