"use client";

import { Loader2 } from "lucide-react";
import type { BpmnEditProposal } from "@/lib/api/agent-service";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";

interface BpmnEditProposalsPanelProps {
  proposals: BpmnEditProposal[];
  canEdit: boolean;
  drafting: boolean;
  applyingProposalKey: string | null;
  onAccept: (proposal: BpmnEditProposal) => void;
  onDismiss: (proposal: BpmnEditProposal) => void;
}

export function getProposalKey(proposal: BpmnEditProposal): string {
  return [
    proposal.op,
    proposal.taskId ?? "new",
    proposal.afterTaskId ?? "start",
    proposal.name ?? "same",
    proposal.rationale,
  ].join("::");
}

function getProposalTitle(proposal: BpmnEditProposal): string {
  switch (proposal.op) {
    case "add":
      return proposal.name ?? "Add step";
    case "remove":
      return `Remove ${proposal.taskId ?? "step"}`;
    case "rename":
      return `${proposal.taskId ?? "step"} -> ${proposal.name ?? "Rename"}`;
    case "reorder":
      return `Move ${proposal.taskId ?? "step"}`;
  }
}

function getProposalMeta(proposal: BpmnEditProposal): string | null {
  switch (proposal.op) {
    case "add":
      return proposal.afterTaskId
        ? `Insert after ${proposal.afterTaskId}`
        : "Insert at start";
    case "remove":
      return proposal.taskId ? `Task ${proposal.taskId}` : null;
    case "rename":
      return proposal.taskId ? `Rename ${proposal.taskId}` : null;
    case "reorder":
      return proposal.afterTaskId
        ? `Place after ${proposal.afterTaskId}`
        : "Move to start";
  }
}

function getBadgeVariant(
  proposal: BpmnEditProposal,
): "default" | "destructive" | "outline" | "secondary" {
  switch (proposal.op) {
    case "add":
      return "default";
    case "remove":
      return "destructive";
    case "rename":
      return "secondary";
    case "reorder":
      return "outline";
  }
}

export function BpmnEditProposalsPanel({
  proposals,
  canEdit,
  drafting,
  applyingProposalKey,
  onAccept,
  onDismiss,
}: BpmnEditProposalsPanelProps): React.ReactNode {
  return (
    <div className="space-y-3 rounded-lg border border-border bg-card p-4">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-sm font-medium">AI structure proposals</p>
          <p className="text-xs text-muted-foreground">
            Proposals do not change the diagram until you Accept.
          </p>
        </div>
        {drafting ? <Loader2 className="mt-0.5 size-4 animate-spin" /> : null}
      </div>

      {proposals.length === 0 ? (
        <p className="text-xs text-muted-foreground">
          {drafting
            ? "Drafting grounded BPMN structure suggestions..."
            : "No structure proposals yet. Draft grounded add, remove, rename, or reorder suggestions from current BPMN context."}
        </p>
      ) : (
        <div className="space-y-2">
          {proposals.map((proposal) => {
            const proposalKey = getProposalKey(proposal);
            const busy = applyingProposalKey === proposalKey;
            const meta = getProposalMeta(proposal);

            return (
              <div
                key={proposalKey}
                className="space-y-3 rounded-md border border-primary/20 bg-primary/5 p-3"
              >
                <div className="flex items-start justify-between gap-3">
                  <div className="space-y-1">
                    <p className="text-sm font-medium">
                      {getProposalTitle(proposal)}
                    </p>
                    <div className="flex flex-wrap items-center gap-1.5">
                      <Badge variant={getBadgeVariant(proposal)}>
                        {proposal.op}
                      </Badge>
                      {meta ? (
                        <Badge
                          variant="outline"
                          className="font-mono text-[10px]"
                        >
                          {meta}
                        </Badge>
                      ) : null}
                    </div>
                  </div>
                  {busy ? <Loader2 className="size-4 animate-spin" /> : null}
                </div>

                <p className="text-xs text-muted-foreground">
                  {proposal.rationale}
                </p>

                {canEdit ? (
                  <div className="flex gap-2">
                    <Button
                      size="sm"
                      disabled={drafting || applyingProposalKey !== null}
                      onClick={() => onAccept(proposal)}
                    >
                      Accept
                    </Button>
                    <Button
                      size="sm"
                      variant="outline"
                      disabled={drafting || applyingProposalKey !== null}
                      onClick={() => onDismiss(proposal)}
                    >
                      Dismiss
                    </Button>
                  </div>
                ) : null}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
