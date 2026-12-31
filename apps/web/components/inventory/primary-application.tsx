"use client";

import {
  ApplicationPicker,
  useTagging,
  type TagApplications,
} from "@/components/inventory/application-picker";
import { StatusBanner } from "@/components/shared/status-banner";
import {
  applicationName,
  withPrimary,
  type InventoryView,
} from "@/lib/inventory/inventory";

const CHIP = "rounded-full border px-3 py-1 text-sm";

interface PrimaryApplicationProps {
  inventory: InventoryView;
  applicationIds: string[];
  canEdit: boolean;
  busy: boolean;
  onTag: TagApplications;
  onRetry: () => void;
}

/** The workshop's one question: the main application. The others stay. */
export function PrimaryApplication({
  inventory,
  applicationIds,
  canEdit,
  busy,
  onTag,
  onRetry,
}: PrimaryApplicationProps): React.ReactNode {
  const { saving, failure, tag } = useTagging(onTag);
  const [primary = null, ...others] = applicationIds;
  const chips = canEdit ? others : applicationIds;

  return (
    <>
      {canEdit ? (
        <div className="w-[260px]">
          <ApplicationPicker
            inventory={inventory}
            value={primary}
            placeholder="Main application"
            exclude={others}
            noneLabel={
              others.length > 0 && primary !== null
                ? `Take ${applicationName(inventory, primary)} off this step`
                : "No application: done by hand"
            }
            disabled={busy || saving}
            onPick={(next) =>
              void tag({ systems: withPrimary(applicationIds, next) })
            }
            onAdd={(name) =>
              tag({ systems: others, newApplication: { name, primary: true } })
            }
            onRetry={onRetry}
          />
        </div>
      ) : null}
      {chips.length > 0 && canEdit ? (
        <span className="text-sm text-muted-foreground">also</span>
      ) : null}
      {chips.map((id) => (
        <span key={id} className={`${CHIP} border-border text-muted-foreground`}>
          {applicationName(inventory, id)}
        </span>
      ))}
      {applicationIds.length === 0 && !canEdit ? (
        <span
          className={`${CHIP} border-status-warning-border bg-status-warning-surface text-status-warning-foreground`}
        >
          No application: done by hand today
        </span>
      ) : null}
      {failure ? (
        <div className="w-full">
          <StatusBanner variant="error" message={failure} />
        </div>
      ) : null}
    </>
  );
}
