"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { Loader2, Sparkles } from "lucide-react";
import { agentService } from "@/lib/api/agent-service";
import { solutionsService } from "@/lib/api/solutions-service";
import { runWorkspaceLoad, type WorkspaceLoadKind } from "@/lib/api/workspace-load";
import { WorkspaceLoadSwitch } from "@/components/engagements/workspace-load-switch";
import { useRole } from "@/lib/context/role-context";
import { notifyWizardProgressChanged } from "@/lib/constants/navigation";
import type { StreamDisplayInfo } from "@/lib/process/current-flow-model";
import type {
  EnterpriseFunction,
  FunctionalUnit,
  Initiative,
  InitiativeHorizon,
  SolutionStatus,
} from "@/lib/types";
import { InitiativeCard } from "@/components/initiatives/initiative-card";
import { InitiativeLinkage } from "@/components/initiatives/initiative-linkage";
import { StreamChipBar } from "@/components/streams/stream-chip-bar";
import { StatusBanner } from "@/components/shared/status-banner";
import type { StatusBannerVariant } from "@/components/shared/status-banner";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";

const HORIZON_RANK: Record<InitiativeHorizon, number> = {
  now: 0,
  next: 1,
  later: 2,
};

interface BannerState {
  variant: StatusBannerVariant;
  message: string;
}

/**
 * What a status write reports when it succeeds. Keyed on `SolutionStatus`
 * rather than branched on `status === "accepted"`, so a restore cannot report
 * itself as a dismissal and a fourth status cannot inherit a third's wording
 * (`ambiguous-signals`).
 */
const STATUS_BANNER: Record<
  SolutionStatus,
  { variant: StatusBannerVariant; message: (name: string) => string }
> = {
  draft: {
    variant: "info",
    message: (name) => `Restored “${name}” to draft.`,
  },
  accepted: {
    variant: "success",
    message: (name) => `Accepted “${name}”.`,
  },
  dismissed: {
    variant: "info",
    message: (name) => `Dismissed “${name}”.`,
  },
};

interface InitiativesWorkspaceProps {
  engagementId: string;
  streamDisplays?: StreamDisplayInfo[];
  enterpriseFunctions?: EnterpriseFunction[];
  functionUnits?: FunctionalUnit[];
  loadedStreamIds?: string[];
}

function sortInitiatives(items: Initiative[]): Initiative[] {
  return [...items].sort((a, b) => {
    const horizon = HORIZON_RANK[a.horizon] - HORIZON_RANK[b.horizon];
    if (horizon !== 0) {
      return horizon;
    }
    if (a.source === "heuristic" && b.source !== "heuristic") {
      return -1;
    }
    if (b.source === "heuristic" && a.source !== "heuristic") {
      return 1;
    }
    return a.name.localeCompare(b.name);
  });
}

export function InitiativesWorkspace({
  engagementId,
  streamDisplays,
  enterpriseFunctions,
  functionUnits,
  loadedStreamIds = [],
}: InitiativesWorkspaceProps): React.ReactNode {
  const { canEdit } = useRole();
  const [initiatives, setInitiatives] = useState<Initiative[]>([]);
  const [selected, setSelected] = useState<Initiative | null>(null);
  const [activeStream, setActiveStream] = useState(loadedStreamIds[0] ?? "");
  const [loading, setLoading] = useState(true);
  const [loadKind, setLoadKind] = useState<WorkspaceLoadKind>("ok");
  const [drafting, setDrafting] = useState(false);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [banner, setBanner] = useState<BannerState | null>(null);
  const [pendingDismiss, setPendingDismiss] = useState<Initiative | null>(null);

  const load = useCallback(async (): Promise<void> => {
    setLoading(true);
    await runWorkspaceLoad(async () => {
      const data = await solutionsService.listInitiatives(engagementId);
      const sorted = sortInitiatives(data);
      setInitiatives(sorted);
      setSelected((current) =>
        current
          ? (sorted.find((item) => item.id === current.id) ?? sorted[0] ?? null)
          : (sorted[0] ?? null),
      );
    }, setLoadKind);
    setLoading(false);
  }, [engagementId]);

  useEffect(() => {
    void load();
  }, [load]);

  const canDraft = canEdit && loadedStreamIds.length >= 2 && !drafting;

  const visible = useMemo(() => {
    if (!activeStream) {
      return initiatives;
    }
    return initiatives.filter((item) => item.streams.includes(activeStream));
  }, [activeStream, initiatives]);

  useEffect(() => {
    if (visible.length === 0) {
      return;
    }
    if (!selected || !visible.some((item) => item.id === selected.id)) {
      setSelected(visible[0]);
    }
  }, [visible, selected]);

  const activeLabel =
    streamDisplays?.find((item) => item.id === activeStream)?.label ??
    activeStream;

  const handleDraft = async (): Promise<void> => {
    if (!canDraft) {
      return;
    }
    setDrafting(true);
    setBanner(null);
    try {
      const result = await agentService.draftInitiatives(engagementId);
      await load();
      notifyWizardProgressChanged();
      const count = result.initiatives.length;
      const fromScores = result.initiatives.filter(
        (item) => item.source === "heuristic",
      ).length;
      if (result.source === "heuristic") {
        setBanner({
          variant: count > 0 ? "success" : "info",
          message:
            count > 0
              ? `Drafted ${count} initiative candidate(s) from alignment scores (AI unavailable).`
              : "No shared low scores across processes. Nothing new was drafted.",
        });
      } else {
        const fromAi = count - fromScores;
        setBanner({
          variant: "success",
          message: `AI drafted ${fromAi} initiative candidate(s) (${result.source}) — ${fromScores} from alignment scores.`,
        });
      }
    } catch (error) {
      setBanner({
        variant: "error",
        message:
          error instanceof Error
            ? `Drafting failed: ${error.message}`
            : "Drafting failed.",
      });
    }
    setDrafting(false);
  };

  const handleStatus = async (
    initiative: Initiative,
    status: SolutionStatus,
  ): Promise<void> => {
    setBusyId(initiative.id);
    setBanner(null);
    try {
      const updated = await solutionsService.setInitiativeStatus(
        engagementId,
        initiative.id,
        status,
      );
      setInitiatives((current) =>
        sortInitiatives(
          current.map((item) => (item.id === updated.id ? updated : item)),
        ),
      );
      setSelected((current) =>
        current?.id === updated.id ? updated : current,
      );
      notifyWizardProgressChanged();
      setBanner({
        variant: STATUS_BANNER[status].variant,
        message: STATUS_BANNER[status].message(updated.name),
      });
    } catch (error) {
      setBanner({
        variant: "error",
        message:
          error instanceof Error ? error.message : "Status change failed.",
      });
    }
    setBusyId(null);
  };

  if (loading || loadKind !== "ok") {
    return (
      <WorkspaceLoadSwitch
        loading={loading}
        kind={loadKind}
        onRetry={() => void load()}
        loadingMessage="Loading initiatives…"
      />
    );
  }

  return (
    <div className="mx-auto flex max-w-[1600px] flex-col gap-4">
      <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <div className="space-y-2">
          <p className="text-sm text-muted-foreground">
            Cross-process moves. Alignment scores draft candidates first; AI
            adds more when it is available.
          </p>
          {loadedStreamIds.length > 0 ? (
            <StreamChipBar
              streams={loadedStreamIds}
              active={activeStream || loadedStreamIds[0]}
              streamDisplays={streamDisplays}
              onSelect={setActiveStream}
            />
          ) : null}
        </div>
        {canEdit ? (
          <Button
            size="sm"
            className="gap-1.5"
            disabled={!canDraft}
            onClick={() => void handleDraft()}
          >
            {drafting ? (
              <Loader2 className="size-4 animate-spin" />
            ) : (
              <Sparkles className="size-4" />
            )}
            Draft initiatives with AI
          </Button>
        ) : null}
      </div>

      {loadedStreamIds.length < 2 ? (
        <StatusBanner
          variant="warning"
          message="Needs at least two loaded processes. Initiatives span processes; single-process ideas stay in Gap Analysis."
        />
      ) : null}

      {banner ? (
        <StatusBanner
          variant={banner.variant}
          message={banner.message}
          onDismiss={() => setBanner(null)}
        />
      ) : null}

      {initiatives.length === 0 ? (
        <div className="mx-auto max-w-2xl space-y-3 rounded-xl border border-dashed border-border bg-card p-6 text-center">
          <p className="font-medium">No initiative candidates yet</p>
          <p className="text-sm text-muted-foreground">
            Draft reads alignment scores first, then asks AI. Shared low scores
            across two or more processes become candidates.
          </p>
        </div>
      ) : visible.length === 0 ? (
        <div className="rounded-xl border border-dashed border-border bg-card p-6 text-sm text-muted-foreground">
          No initiatives touch {activeLabel}. Other processes still have
          candidates.
        </div>
      ) : (
        <div className="grid gap-4 xl:grid-cols-[420px_minmax(0,1fr)]">
          <div className="space-y-3">
            {visible.map((initiative) => (
              <InitiativeCard
                key={initiative.id}
                initiative={initiative}
                selected={selected?.id === initiative.id}
                canEdit={canEdit}
                busy={busyId === initiative.id}
                streamDisplays={streamDisplays}
                enterpriseFunctions={enterpriseFunctions}
                functionUnits={functionUnits}
                onSelect={setSelected}
                onAccept={(item) => void handleStatus(item, "accepted")}
                onDismiss={(item) => setPendingDismiss(item)}
                onRestore={(item) => void handleStatus(item, "draft")}
              />
            ))}
          </div>
          <InitiativeLinkage
            initiative={
              selected && visible.some((item) => item.id === selected.id)
                ? selected
                : (visible[0] ?? null)
            }
            streamDisplays={streamDisplays}
            streamOrder={loadedStreamIds}
          />
        </div>
      )}

      <Dialog
        open={pendingDismiss !== null}
        onOpenChange={(open) => {
          if (!open) {
            setPendingDismiss(null);
          }
        }}
      >
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Dismiss this initiative?</DialogTitle>
            <DialogDescription>
              Dismiss{" "}
              <span className="font-medium text-foreground">
                {pendingDismiss?.name}
              </span>
              ? It leaves the active portfolio. You can restore it to draft
              afterwards, but its narrative is the model&apos;s output and
              cannot be edited.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button
              type="button"
              variant="outline"
              onClick={() => setPendingDismiss(null)}
            >
              Cancel
            </Button>
            <Button
              type="button"
              variant="destructive"
              disabled={busyId !== null}
              onClick={() => {
                const target = pendingDismiss;
                setPendingDismiss(null);
                if (target) {
                  void handleStatus(target, "dismissed");
                }
              }}
            >
              Dismiss initiative
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
