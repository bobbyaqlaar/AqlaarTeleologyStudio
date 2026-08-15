"use client";

import { Check, X } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

export type DraftStatus = "draft" | "accepted" | "dismissed";

export interface DraftActionCardProps {
  title: string;
  status: DraftStatus;
  canEdit: boolean;
  busy: boolean;
  badges?: React.ReactNode;
  children?: React.ReactNode;
  className?: string;
  onClick?: () => void;
  onAccept: () => void;
  onDismiss: () => void;
}

/** Shared Accept/Dismiss card chrome for initiatives and solution options. */
export function DraftActionCard({
  title,
  status,
  canEdit,
  busy,
  badges,
  children,
  className,
  onClick,
  onAccept,
  onDismiss,
}: DraftActionCardProps): React.ReactNode {
  return (
    <div
      className={cn(
        "space-y-3 rounded-lg border border-border bg-card p-4",
        status === "accepted" && "border-emerald-500/40",
        status === "dismissed" && "opacity-50",
        onClick && "cursor-pointer transition-colors hover:bg-muted/10",
        className,
      )}
      onClick={onClick}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="space-y-1">
          <p className="font-medium leading-snug">{title}</p>
          {badges ? (
            <div className="flex flex-wrap items-center gap-1.5">{badges}</div>
          ) : null}
        </div>
        {status !== "draft" ? (
          <Badge
            variant={status === "accepted" ? "default" : "secondary"}
            className="capitalize"
          >
            {status}
          </Badge>
        ) : null}
      </div>
      {children}
      {canEdit && status === "draft" ? (
        <div
          className="flex gap-2"
          onClick={(e) => e.stopPropagation()}
        >
          <Button
            size="sm"
            disabled={busy}
            className="gap-1.5"
            onClick={onAccept}
          >
            <Check className="size-3.5" />
            Accept
          </Button>
          <Button
            size="sm"
            variant="outline"
            disabled={busy}
            className="gap-1.5"
            onClick={onDismiss}
          >
            <X className="size-3.5" />
            Dismiss
          </Button>
        </div>
      ) : null}
    </div>
  );
}
