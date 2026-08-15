"use client";

import { VALUE_STREAM_META } from "@/lib/constants/value-streams";
import type { ValueStreamType } from "@/lib/types";
import { Button } from "@/components/ui/button";

export interface StreamChipBarProps {
  streams: ValueStreamType[];
  active: ValueStreamType;
  onSelect: (stream: ValueStreamType) => void;
  /** Optional filter order; defaults to `streams` order. */
  order?: ValueStreamType[];
}

/** Shared stream switcher chips (teleology / alignment / reality / ask). */
export function StreamChipBar({
  streams,
  active,
  onSelect,
  order,
}: StreamChipBarProps): React.ReactNode {
  const list = (order ?? streams).filter((s) => streams.includes(s));
  return (
    <div className="flex flex-wrap gap-2">
      {list.map((streamType) => (
        <Button
          key={streamType}
          size="sm"
          variant={streamType === active ? "default" : "outline"}
          onClick={() => onSelect(streamType)}
        >
          {VALUE_STREAM_META[streamType].shortLabel}
        </Button>
      ))}
    </div>
  );
}
