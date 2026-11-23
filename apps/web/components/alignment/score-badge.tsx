"use client";

import { cn } from "@/lib/utils";

export function scoreTone(score: number): {
  text: string;
  bar: string;
  bg: string;
} {
  if (score >= 70) {
    return {
      text: "text-status-success-foreground",
      bar: "bg-status-success-border",
      bg: "bg-status-success-surface",
    };
  }
  if (score >= 40) {
    return {
      text: "text-status-warning-foreground",
      bar: "bg-status-warning-border",
      bg: "bg-status-warning-surface",
    };
  }
  return {
    text: "text-status-error-foreground",
    bar: "bg-status-error-border",
    bg: "bg-status-error-surface",
  };
}

interface ScoreBadgeProps {
  score: number;
  className?: string;
}

export function ScoreBadge({
  score,
  className,
}: ScoreBadgeProps): React.ReactNode {
  const tone = scoreTone(score);
  return (
    <div className={cn("flex items-center gap-2", className)}>
      <span className={cn("text-sm font-semibold tabular-nums", tone.text)}>
        {score}
      </span>
      <div className="h-1.5 w-16 overflow-hidden rounded-full bg-muted">
        <div
          className={cn("h-full rounded-full", tone.bar)}
          style={{ width: `${Math.min(score, 100)}%` }}
        />
      </div>
    </div>
  );
}
