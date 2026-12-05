"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { Loader2, RefreshCw, Scale, Sparkles } from "lucide-react";
import { agentService } from "@/lib/api/agent-service";
import { alignmentService } from "@/lib/api/alignment-service";
import { solutionsService } from "@/lib/api/solutions-service";
import {
  runWorkspaceLoad,
  workspaceKindForPayload,
  type WorkspaceLoadKind,
} from "@/lib/api/workspace-load";
import { prioritizeGapUnits } from "@/lib/alignment/gap-priority";
import { notifyWizardProgressChanged } from "@/lib/constants/navigation";
import { WorkspaceLoadSwitch } from "@/components/engagements/workspace-load-switch";
import { StatusBanner } from "@/components/shared/status-banner";
import { useRole } from "@/lib/context/role-context";
import type { StreamDisplayInfo } from "@/lib/process/current-flow-model";
import type {
  AlignmentReport,
  AlignmentUnit,
  EnterpriseFunction,
  FunctionalUnit,
  SolutionOption,
} from "@/lib/types";
import { AlignmentDetailPanel } from "@/components/alignment/alignment-detail-panel";
import { AlignmentHeatmap } from "@/components/alignment/alignment-heatmap";
import { SolutionOptionCard } from "@/components/alignment/solution-option-card";
import { NoBaselinesEmptyState } from "@/components/streams/no-baselines-empty-state";
import { StreamChipBar } from "@/components/streams/stream-chip-bar";
import { Button, buttonVariants } from "@/components/ui/button";
import { cn } from "@/lib/utils";

type BannerState = {
  variant: "info" | "success" | "warning" | "error";
  message: string;
} | null;

interface AlignmentWorkspaceProps {
  engagementId: string;
  streamDisplays?: StreamDisplayInfo[];
  enterpriseFunctions?: EnterpriseFunction[];
  functionUnits?: FunctionalUnit[];
}

export function AlignmentWorkspace({
  engagementId,
  streamDisplays,
  enterpriseFunctions,
  functionUnits,
}: AlignmentWorkspaceProps): React.ReactNode {
  const { canEdit } = useRole();
  const [report, setReport] = useState<AlignmentReport | null>(null);
  const [options, setOptions] = useState<SolutionOption[]>([]);
  const [activeStream, setActiveStream] = useState<string | null>(null);
  const [selectedUnit, setSelectedUnit] = useState<AlignmentUnit | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadKind, setLoadKind] = useState<WorkspaceLoadKind>("ok");
  const [bridging, setBridging] = useState(false);
  const [busyOptionId, setBusyOptionId] = useState<string | null>(null);
  const [banner, setBanner] = useState<BannerState>(null);

  const displayById = useMemo(
    () => new Map((streamDisplays ?? []).map((item) => [item.id, item])),
    [streamDisplays],
  );
  const activeDisplay = activeStream
    ? (displayById.get(activeStream) ?? null)
    : null;

  const loadAll = useCallback(async (): Promise<void> => {
    setLoading(true);
    await runWorkspaceLoad(async () => {
      const [reportData, optionsData] = await Promise.all([
        alignmentService.getReport(engagementId),
        solutionsService.listOptions(engagementId),
      ]);
      setReport(reportData);
      setOptions(optionsData);
      setActiveStream((current) => {
        if (
          current &&
          reportData.streams.some((s) => s.streamType === current)
        ) {
          return current;
        }
        return reportData.streams[0]?.streamType ?? null;
      });
    }, setLoadKind);
    setLoading(false);
  }, [engagementId]);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      void loadAll();
    }, 0);
    return () => window.clearTimeout(timer);
  }, [loadAll]);

  const stream = useMemo(() => {
    const raw =
      report?.streams.find((s) => s.streamType === activeStream) ?? null;
    if (!raw) {
      return null;
    }
    return { ...raw, units: prioritizeGapUnits(raw.units) };
  }, [report, activeStream]);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setSelectedUnit((current) => {
        if (!stream) {
          return null;
        }
        if (current) {
          const match = stream.units.find(
            (u) => u.functionUnit === current.functionUnit,
          );
          if (match) {
            return match;
          }
        }
        return stream.units[0] ?? null;
      });
    }, 0);
    return () => window.clearTimeout(timer);
  }, [stream]);

  const streamOptions = useMemo(
    () => options.filter((option) => option.streamType === activeStream),
    [options, activeStream],
  );

  const chipStreams = useMemo(
    () => (report ? report.streams.map((s) => s.streamType) : []),
    [report],
  );

  const handleBridgeGaps = async (): Promise<void> => {
    if (!activeStream || !canEdit) {
      return;
    }
    setBridging(true);
    setBanner(null);
    try {
      const result = await agentService.bridgeGaps(engagementId, activeStream);
      setOptions((current) => [
        ...current.filter(
          (option) =>
            option.streamType !== activeStream || option.status !== "draft",
        ),
        ...result.options,
      ]);
      notifyWizardProgressChanged();
      setBanner({
        variant: "success",
        message: `AI drafted ${result.options.length} solution option(s) (${result.source}) — accept or dismiss below.`,
      });
    } catch (error) {
      setBanner({
        variant: "error",
        message:
          error instanceof Error
            ? `Gap bridging failed: ${error.message}`
            : "Gap bridging failed.",
      });
    }
    setBridging(false);
  };

  const handleOptionStatus = async (
    option: SolutionOption,
    status: "accepted" | "dismissed",
  ): Promise<void> => {
    setBusyOptionId(option.id);
    setBanner(null);
    try {
      const updated = await solutionsService.setOptionStatus(
        engagementId,
        option.id,
        status,
      );
      setOptions((current) =>
        current.map((item) => (item.id === updated.id ? updated : item)),
      );
      notifyWizardProgressChanged();
      if (status === "accepted") {
        setBanner({
          variant: "success",
          message:
            "Option accepted — folded into draft target outcomes where applicable.",
        });
      } else {
        setBanner({
          variant: "info",
          message: "Option dismissed.",
        });
      }
    } catch (error) {
      setBanner({
        variant: "error",
        message:
          error instanceof Error ? error.message : "Status change failed.",
      });
    }
    setBusyOptionId(null);
  };

  if (loading || loadKind !== "ok" || !report) {
    return (
      <WorkspaceLoadSwitch
        loading={loading}
        kind={workspaceKindForPayload(loadKind, report != null)}
        onRetry={() => void loadAll()}
        loadingMessage="Computing gap analysis…"
      />
    );
  }

  if (report.streams.length === 0) {
    return (
      <NoBaselinesEmptyState
        engagementId={engagementId}
        description="Include at least one process to compare Reality against Target."
      />
    );
  }

  return (
    <div className="mx-auto flex max-w-[1600px] flex-col gap-4">
      <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <StreamChipBar
          streams={chipStreams}
          active={activeStream ?? chipStreams[0] ?? ""}
          streamDisplays={streamDisplays}
          onSelect={setActiveStream}
        />
        <div className="flex items-center gap-2">
          <Button
            size="sm"
            variant="ghost"
            className="gap-1.5"
            onClick={() => void loadAll()}
          >
            <RefreshCw className="size-4" />
            Refresh
          </Button>
          {canEdit ? (
            <Button
              size="sm"
              className="gap-1.5"
              disabled={
                bridging ||
                !activeStream ||
                !stream?.units.some((unit) => unit.goals.length > 0)
              }
              title={
                stream?.units.some((unit) => unit.goals.length > 0)
                  ? undefined
                  : "Add a goal before bridging gaps."
              }
              onClick={() => void handleBridgeGaps()}
            >
              {bridging ? (
                <Loader2 className="size-4 animate-spin" />
              ) : (
                <Sparkles className="size-4" />
              )}
              Bridge gaps with AI
            </Button>
          ) : null}
        </div>
      </div>

      {banner ? (
        <StatusBanner
          variant={banner.variant}
          message={banner.message}
          onDismiss={() => setBanner(null)}
        />
      ) : null}

      {stream ? (
        <div className="space-y-4">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <p className="text-sm text-muted-foreground">
              Lowest alignment scores first — close the biggest Reality vs
              Target gaps before continuing to Initiatives.
            </p>
            <Link
              href={`/engagements/${engagementId}/reality`}
              data-slot="reality-compare-link"
              className={cn(
                buttonVariants({ variant: "outline", size: "sm" }),
                "shrink-0 gap-1.5",
              )}
            >
              <Scale className="size-4" aria-hidden />
              Compare against the loaded baseline
            </Link>
          </div>
          <AlignmentHeatmap
            stream={stream}
            selectedUnit={selectedUnit}
            onSelect={setSelectedUnit}
            streamDisplay={activeDisplay}
            enterpriseFunctions={enterpriseFunctions}
            functionUnits={functionUnits}
          />

          <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_480px]">
            <AlignmentDetailPanel
              streamType={stream.streamType}
              unit={selectedUnit}
              streamDisplay={activeDisplay}
              enterpriseFunctions={enterpriseFunctions}
              functionUnits={functionUnits}
            />

            <div className="space-y-3">
              <div>
                <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
                  Solution options
                  {activeDisplay ? ` · ${activeDisplay.shortLabel}` : ""}
                </p>
                <p className="text-sm text-muted-foreground">
                  AI-drafted moves that close Reality → Target gaps. Accept to
                  fold into draft artefacts.
                </p>
              </div>
              {streamOptions.length === 0 ? (
                <div className="rounded-lg border border-dashed border-border p-6 text-sm text-muted-foreground">
                  No options drafted yet. Run “Bridge gaps with AI”.
                </div>
              ) : (
                streamOptions.map((option) => (
                  <SolutionOptionCard
                    key={option.id}
                    option={option}
                    canEdit={canEdit}
                    busy={busyOptionId === option.id}
                    enterpriseFunctions={enterpriseFunctions}
                    functionUnits={functionUnits}
                    onAccept={(o) => void handleOptionStatus(o, "accepted")}
                    onDismiss={(o) => void handleOptionStatus(o, "dismissed")}
                  />
                ))
              )}
            </div>
          </div>
        </div>
      ) : null}
    </div>
  );
}
