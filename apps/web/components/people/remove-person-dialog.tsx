"use client";

import { RemoveDialog } from "@/components/shared/remove-dialog";
import type { Participant } from "@/lib/types";

interface RemovePersonDialogProps {
  person: Participant;
  isSelf: boolean;
  /** Removes, and resolves to the reason when it did not. */
  onRemove: () => Promise<string | null>;
  onClose: () => void;
}

export function RemovePersonDialog({
  person,
  isSelf,
  onRemove,
  onClose,
}: RemovePersonDialogProps): React.ReactNode {
  return (
    <RemoveDialog
      title={isSelf ? "Leave this engagement?" : `Remove ${person.displayName}?`}
      confirmLabel={isSelf ? "Leave engagement" : "Remove person"}
      onRemove={onRemove}
      onClose={onClose}
    >
      {isSelf
        ? "You lose access at once, and only another consultant can add you again. "
        : "They lose access at once. You can add them again later. "}
      {isSelf ? "Your" : "Their"} comments, approvals and audit entries stay,
      with the name on them.
    </RemoveDialog>
  );
}
