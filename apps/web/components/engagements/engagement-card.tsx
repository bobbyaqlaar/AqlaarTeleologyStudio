"use client";

import { useState } from "react";
import Link from "next/link";
import { ArrowRight, MoreHorizontal, Trash2 } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { engagementRole, ownRecord } from "@/lib/auth/engagement-role";
import { baselineTally } from "@/lib/scope/stream-scope";
import { engagementService } from "@/lib/services/engagement-service";
import { useRole } from "@/lib/context/role-context";
import type { Engagement } from "@/lib/types";
import { cn } from "@/lib/utils";

interface EngagementCardProps {
  engagement: Engagement;
  onDeleted?: (engagementId: string) => void;
}

const statusVariant: Record<
  Engagement["status"],
  "default" | "secondary" | "outline"
> = {
  active: "default",
  draft: "secondary",
  completed: "outline",
};

export function EngagementCard({
  engagement,
  onDeleted,
}: EngagementCardProps): React.ReactNode {
  const { signInRole, userId } = useRole();
  const record = ownRecord(engagement.participants, userId);
  const canEdit = engagementRole(signInRole, record?.role) === "consultant";
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const tally = baselineTally(engagement.valueStreams);

  const handleDelete = async (): Promise<void> => {
    setDeleting(true);
    setError(null);
    try {
      await engagementService.delete(engagement.id);
      onDeleted?.(engagement.id);
      setConfirmOpen(false);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to delete engagement.",
      );
    }
    setDeleting(false);
  };

  return (
    <>
      <Card
        data-slot="engagement-row"
        size="sm"
        className="py-0 transition-all duration-200 hover:border-primary/40"
      >
        <CardContent className="flex flex-col gap-3 p-4 sm:flex-row sm:items-center sm:gap-4">
          <div className="min-w-0 flex-1 space-y-0.5">
            <p className="truncate font-medium">{engagement.name}</p>
            <p className="truncate text-sm text-muted-foreground">
              {engagement.client}
            </p>
          </div>
          <Badge variant={statusVariant[engagement.status]} className="capitalize">
            {engagement.status}
          </Badge>
          <span className="text-xs whitespace-nowrap text-muted-foreground">
            {tally.loaded}/{tally.inScope} baselines
          </span>
          <div className="flex shrink-0 items-center gap-1">
            <Link
              href={`/engagements/${engagement.id}`}
              className={cn(buttonVariants({ size: "sm" }), "gap-2")}
            >
              Open engagement
              <ArrowRight className="size-4" />
            </Link>
            {canEdit ? (
              <DropdownMenu>
                <DropdownMenuTrigger
                  aria-label="More actions"
                  className={cn(buttonVariants({ variant: "ghost", size: "icon-sm" }))}
                >
                  <MoreHorizontal className="size-4" />
                </DropdownMenuTrigger>
                <DropdownMenuContent align="end">
                  <DropdownMenuItem
                    variant="destructive"
                    onClick={() => setConfirmOpen(true)}
                  >
                    <Trash2 />
                    Delete
                  </DropdownMenuItem>
                </DropdownMenuContent>
              </DropdownMenu>
            ) : null}
          </div>
        </CardContent>
      </Card>

      <Dialog open={confirmOpen} onOpenChange={setConfirmOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Delete engagement?</DialogTitle>
            <DialogDescription>
              Permanently remove <strong>{engagement.name}</strong> and all
              process, ontology, teleology, and connector data. Audit history is
              retained.
            </DialogDescription>
          </DialogHeader>
          {error ? (
            <p className="text-sm text-destructive">{error}</p>
          ) : null}
          <DialogFooter>
            <Button
              variant="outline"
              disabled={deleting}
              onClick={() => setConfirmOpen(false)}
            >
              Cancel
            </Button>
            <Button
              variant="destructive"
              disabled={deleting}
              onClick={() => void handleDelete()}
            >
              {deleting ? "Deleting…" : "Delete engagement"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
}
