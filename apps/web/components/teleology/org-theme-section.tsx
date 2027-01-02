"use client";

import { ORG_THEMES } from "@/lib/constants/org-themes";
import type { OrgAmbitions } from "@/lib/types";
import { BusinessValues } from "@/components/shared/business-values";
import { StringListField } from "@/components/teleology/string-list-field";
import { cn } from "@/lib/utils";

interface OrgThemeSectionProps {
  orgAmbitions: OrgAmbitions;
  disabled?: boolean;
  onChange: (orgAmbitions: OrgAmbitions) => void;
}

export function OrgThemeSection({
  orgAmbitions,
  disabled = false,
  onChange,
}: OrgThemeSectionProps): React.ReactNode {
  return (
    <div className="space-y-4">
      <div>
        <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
          Business values
        </p>
        <p className="text-xs text-muted-foreground">
          What this should do for each of them.
        </p>
      </div>

      <BusinessValues className="grid gap-4 lg:grid-cols-2">
        {(theme) => (
          <div
            key={theme.id}
            className={cn(
              "rounded-lg border border-border bg-card/50 p-3",
              theme.surfaceClass,
            )}
          >
            <StringListField
              id={`org-${theme.id}`}
              label={theme.label}
              description={theme.description}
              items={orgAmbitions[theme.id]}
              disabled={disabled}
              placeholder="Add one…"
              onChange={(items) =>
                onChange({
                  ...orgAmbitions,
                  [theme.id]: items,
                })
              }
            />
          </div>
        )}
      </BusinessValues>
    </div>
  );
}

export function OrgThemeSummary({
  orgAmbitions,
}: {
  orgAmbitions: OrgAmbitions;
}): React.ReactNode {
  const active = ORG_THEMES.filter(
    (theme) => orgAmbitions[theme.id].length > 0,
  );

  if (active.length === 0) {
    return (
      <span className="text-xs text-muted-foreground">None named</span>
    );
  }

  return (
    <div className="flex flex-wrap gap-1">
      {active.map((theme) => (
        <span
          key={theme.id}
          className={cn(
            "inline-flex items-center rounded border px-1.5 py-0.5 text-[10px] font-medium",
            theme.badgeClass,
          )}
        >
          {theme.shortLabel} · {orgAmbitions[theme.id].length}
        </span>
      ))}
    </div>
  );
}
