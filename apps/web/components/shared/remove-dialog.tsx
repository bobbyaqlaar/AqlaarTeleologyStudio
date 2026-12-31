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

interface RemoveDialogProps {
  title: string;
  /** What is lost, and what stays. */
  children: React.ReactNode;
  confirmLabel: string;
  /** Removes, and resolves to the reason when it did not. */
  onRemove: () => Promise<string | null>;
  onClose: () => void;
}

/** Asks before something is removed, and stays open when that fails. */
export function RemoveDialog({
  title,
  children,
  confirmLabel,
  onRemove,
  onClose,
}: RemoveDialogProps): React.ReactNode {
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
          <DialogTitle className="break-words">{title}</DialogTitle>
          <DialogDescription>{children}</DialogDescription>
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
            {removing ? "Removing…" : confirmLabel}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
