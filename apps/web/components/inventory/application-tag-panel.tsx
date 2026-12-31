"use client";

import { Server, X } from "lucide-react";
import {
  ApplicationPicker,
  useTagging,
  type TagApplications,
} from "@/components/inventory/application-picker";
import { StatusBanner } from "@/components/shared/status-banner";
import { Badge } from "@/components/ui/badge";
import { applicationName, type InventoryView } from "@/lib/inventory/inventory";

interface ApplicationTagPanelProps {
  inventory: InventoryView;
  /** The ids on the selected step. */
  applicationIds: string[];
  canEdit: boolean;
  onTag: TagApplications;
  onRetry: () => void;
}

/** What the selected step runs on. Mount it with the step's id as its key. */
export function ApplicationTagPanel({
  inventory,
  applicationIds,
  canEdit,
  onTag,
  onRetry,
}: ApplicationTagPanelProps): React.ReactNode {
  const { saving, failure, tag } = useTagging(onTag);

  return (
    <section
      aria-label="Applications"
      className="space-y-3 rounded-lg border border-border bg-card p-4"
    >
      <h3 className="flex items-center gap-2 text-sm font-medium">
        <Server className="size-4 text-muted-foreground" aria-hidden />
        Applications
      </h3>
      <p className="text-xs text-muted-foreground">
        Which applications does this step run on today?
      </p>

      {applicationIds.length > 0 ? (
        <div className="flex flex-wrap gap-1.5">
          {applicationIds.map((id) => {
            const name = applicationName(inventory, id);
            return (
              <Badge
                key={id}
                variant="secondary"
                className="h-auto max-w-full gap-1 pr-1 whitespace-normal"
              >
                <span className="min-w-0 break-words">{name}</span>
                {canEdit ? (
                  <button
                    type="button"
                    className="rounded-full p-0.5 hover:bg-muted disabled:opacity-50"
                    disabled={saving}
                    onClick={() =>
                      void tag({
                        systems: applicationIds.filter((other) => other !== id),
                      })
                    }
                    aria-label={`Remove ${name}`}
                  >
                    <X className="size-3" />
                  </button>
                ) : null}
              </Badge>
            );
          })}
        </div>
      ) : (
        <p className="text-xs text-status-warning-foreground">
          No application on this step yet. Capture it in the workshop.
        </p>
      )}

      {canEdit ? (
        <ApplicationPicker
          inventory={inventory}
          value={null}
          placeholder="Add application…"
          exclude={applicationIds}
          disabled={saving}
          onPick={(id) => {
            if (id !== null) {
              void tag({ systems: [...applicationIds, id] });
            }
          }}
          onAdd={(name) => tag({ newApplication: { name } })}
          onRetry={onRetry}
        />
      ) : null}
      {failure ? <StatusBanner variant="error" message={failure} /> : null}
    </section>
  );
}
