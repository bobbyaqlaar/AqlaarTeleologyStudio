"use client";

import {
  VALUE_STREAM_META,
  parseValueStreamId,
} from "@/lib/constants/value-streams";
import type { StreamDisplayInfo } from "@/lib/process/current-flow-model";
import { Button } from "@/components/ui/button";

export interface StreamChipBarProps {
  streams: string[];
  active: string;
  onSelect: (stream: string) => void;
  /** Optional filter order; defaults to `streams` order. */
  order?: string[];
  /** Optional rich labels / provenance from Step 1. */
  streamDisplays?: StreamDisplayInfo[];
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

/** Shared stream switcher chips (teleology / alignment / reality / ask). */
export function StreamChipBar({
  streams,
  active,
  onSelect,
  order,
  streamDisplays,
}: StreamChipBarProps): React.ReactNode {
  const displayById = new Map(
    (streamDisplays ?? []).map((item) => [item.id, item]),
  );
  const list = (order ?? streams).filter((s) => streams.includes(s));
  return (
    <div className="flex flex-wrap gap-2">
      {list.map((streamType) => {
        const display = displayById.get(streamType);
        const label = display?.shortLabel ?? fallbackShortLabel(streamType);
        return (
          <Button
            key={streamType}
            size="sm"
            variant={streamType === active ? "default" : "outline"}
            onClick={() => onSelect(streamType)}
          >
            {label}
          </Button>
        );
      })}
    </div>
  );
}
