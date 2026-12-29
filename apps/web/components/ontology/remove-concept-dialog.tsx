"use client";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";

interface RemoveConceptDialogProps {
  label: string;
  /** What was typed for it is not saved, and goes with it. */
  unsaved: boolean;
  removing: boolean;
  onRemove: () => void;
  onClose: () => void;
  /** Takes the focus after a removal ran: the button may be gone. */
  answer: React.RefObject<HTMLDivElement | null>;
}

/** Asks before a business concept is removed for good (PB-156). */
export function RemoveConceptDialog({
  label,
  unsaved,
  removing,
  onRemove,
  onClose,
  answer,
}: RemoveConceptDialogProps): React.ReactNode {
  return (
    <Dialog
      open
      onOpenChange={(open) => {
        if (!open && !removing) {
          onClose();
        }
      }}
    >
      <DialogContent finalFocus={removing ? answer : undefined}>
        <DialogHeader>
          <DialogTitle>Remove “{label}”?</DialogTitle>
          <DialogDescription>
            This cannot be undone.{" "}
            {unsaved ? "Your unsaved changes to it are lost too. " : ""}A
            concept that is in use is not removed: you are told what links to
            it.
          </DialogDescription>
        </DialogHeader>
        <DialogFooter>
          <Button variant="outline" disabled={removing} onClick={onClose}>
            Cancel
          </Button>
          <Button variant="destructive" disabled={removing} onClick={onRemove}>
            {removing ? "Removing…" : "Remove concept"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
