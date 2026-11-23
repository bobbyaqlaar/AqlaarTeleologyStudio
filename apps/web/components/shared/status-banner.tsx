"use client";

import Link from "next/link";
import {
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  Info,
  X,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

export type StatusBannerVariant = "info" | "success" | "warning" | "error";

export interface StatusBannerProps {
  variant: StatusBannerVariant;
  title?: string;
  message: string;
  actionHref?: string;
  actionLabel?: string;
  onAction?: () => void;
  onDismiss?: () => void;
  className?: string;
}

const VARIANT_STYLES: Record<
  StatusBannerVariant,
  {
    container: string;
    icon: React.ComponentType<{ className?: string }>;
    role: "status" | "alert";
    live: "polite" | "assertive";
  }
> = {
  info: {
    container:
      "border-status-info-border bg-status-info-surface text-status-info-foreground",
    icon: Info,
    role: "status",
    live: "polite",
  },
  success: {
    container:
      "border-status-success-border bg-status-success-surface text-status-success-foreground",
    icon: CheckCircle2,
    role: "status",
    live: "polite",
  },
  warning: {
    container:
      "border-status-warning-border bg-status-warning-surface text-status-warning-foreground",
    icon: AlertTriangle,
    role: "status",
    live: "polite",
  },
  error: {
    container:
      "border-status-error-border bg-status-error-surface text-status-error-foreground",
    icon: AlertCircle,
    role: "alert",
    live: "assertive",
  },
};

/** Unified semantic feedback banner styled purely through CSS status tokens. */
export function StatusBanner({
  variant,
  title,
  message,
  actionHref,
  actionLabel,
  onAction,
  onDismiss,
  className,
}: StatusBannerProps): React.ReactNode {
  const style = VARIANT_STYLES[variant];
  const Icon = style.icon;

  return (
    <div
      role={style.role}
      aria-live={style.live}
      data-slot="status-banner"
      data-variant={variant}
      className={cn(
        "flex items-start gap-3 rounded-lg border px-4 py-3 text-sm",
        style.container,
        className,
      )}
    >
      <Icon className="mt-0.5 size-4 shrink-0" aria-hidden />
      <div className="min-w-0 flex-1 space-y-1">
        {title ? <p className="font-medium leading-snug">{title}</p> : null}
        <p className="text-sm opacity-90">{message}</p>
        {actionLabel && actionHref ? (
          <Link
            href={actionHref}
            className="inline-block text-xs font-medium text-primary underline-offset-4 hover:underline"
          >
            {actionLabel}
          </Link>
        ) : null}
        {actionLabel && onAction && !actionHref ? (
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={onAction}
            className="mt-1 h-7 text-xs"
          >
            {actionLabel}
          </Button>
        ) : null}
      </div>
      {onDismiss ? (
        <Button
          type="button"
          variant="ghost"
          size="icon-sm"
          onClick={onDismiss}
          aria-label="Dismiss message"
          className="shrink-0"
        >
          <X className="size-4" />
        </Button>
      ) : null}
    </div>
  );
}
