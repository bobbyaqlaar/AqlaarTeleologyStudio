"use client";

import { useState } from "react";
import { StatusBanner } from "@/components/shared/status-banner";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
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
  const [removing, setRemoving] = useState(false);
  const [failure, setFailure] = useState<string | null>(null);

  const remove = async (): Promise<void> => {
    setRemoving(true);
    setFailure(null);
    setFailure(await onRemove());
    setRemoving(false);
  };

  return (
    <Dialog
      open
      onOpenChange={(open) => {
        if (!open && !removing) {
          onClose();
        }
      }}
    >
      <DialogContent>
        <DialogHeader>
          <DialogTitle>
            {isSelf ? "Leave this engagement?" : `Remove ${person.displayName}?`}
          </DialogTitle>
          <DialogDescription>
            {isSelf
              ? "You lose access at once, and only another consultant can add you again. "
              : "They lose access at once. You can add them again later. "}
            {isSelf ? "Your" : "Their"} comments, approvals and audit entries
            stay, with the name on them.
          </DialogDescription>
        </DialogHeader>
        {failure ? <StatusBanner variant="error" message={failure} /> : null}
        <DialogFooter>
          <Button variant="outline" disabled={removing} onClick={onClose}>
            Cancel
          </Button>
          <Button
            variant="destructive"
            disabled={removing}
            onClick={() => void remove()}
          >
            {removing
              ? "Removing…"
              : isSelf
                ? "Leave engagement"
                : "Remove person"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
