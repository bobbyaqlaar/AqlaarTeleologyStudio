"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { Loader2, Presentation } from "lucide-react";
import { AskPanel } from "@/components/ask/ask-panel";
import { NoBaselinesEmptyState } from "@/components/streams/no-baselines-empty-state";
import { StreamChipBar } from "@/components/streams/stream-chip-bar";
import { WorkspaceLoadSwitch } from "@/components/engagements/workspace-load-switch";
import { realityService } from "@/lib/api/reality-service";
import { runWorkspaceLoad, type WorkspaceLoadKind } from "@/lib/api/workspace-load";
import type { AskPrompt } from "@/lib/ask/types";
import { useAskProcessMutations } from "@/lib/ask/use-ask-process-mutations";
import { useAskSession } from "@/lib/ask/use-ask-session";
import { useInventory } from "@/lib/inventory/use-inventory";
import { commentService } from "@/lib/services/process-service";
import type { StreamDisplayInfo } from "@/lib/process/current-flow-model";
import type {
  RealityObjectiveRow,
  RealityReport,
  RealityStep,
} from "@/lib/types";
import { Button, buttonVariants } from "@/components/ui/button";
import { cn } from "@/lib/utils";

interface RealityWorkspaceProps {
  engagementId: string;
  loadedStreams: string[];
  initialStream?: string;
  streamDisplays?: StreamDisplayInfo[];
}

export function RealityWorkspace({
  engagementId,
  loadedStreams,
  initialStream,
  streamDisplays,
}: RealityWorkspaceProps): React.ReactNode {
  const [activeStream, setActiveStream] = useState<string>(
    initialStream && loadedStreams.includes(initialStream)
      ? initialStream
      : (loadedStreams[0] ?? ""),
  );
  const [report, setReport] = useState<RealityReport | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadKind, setLoadKind] = useState<WorkspaceLoadKind>("ok");
  const [flash, setFlash] = useState<string | null>(null);
  const { inventory, reloadInventory } = useInventory(engagementId);
  const [highlightStepIds, setHighlightStepIds] = useState<string[]>([]);
  const [selectedObjectiveId, setSelectedObjectiveId] = useState<string | null>(
    null,
  );
  const [selectedStepId, setSelectedStepId] = useState<string | null>(null);

  const load = useCallback(async (): Promise<void> => {
    if (loadedStreams.length === 0) {
      setReport(null);
      setLoading(false);
      return;
    }
    setLoading(true);
    await runWorkspaceLoad(async () => {
      const data = await realityService.getReport(engagementId, activeStream);
      setReport(data);
      setSelectedObjectiveId(null);
      setHighlightStepIds([]);
    }, setLoadKind);
    setLoading(false);
  }, [engagementId, activeStream, loadedStreams.length]);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      void load();
    }, 0);
    return () => window.clearTimeout(timer);
  }, [load]);

  useEffect(() => {
    if (!loadedStreams.includes(activeStream) && loadedStreams[0]) {
      const next = loadedStreams[0];
      const timer = window.setTimeout(() => {
        setActiveStream(next);
      }, 0);
      return () => window.clearTimeout(timer);
    }
    return undefined;
  }, [activeStream, loadedStreams]);

  const askSteps = useMemo(
    () =>
      (report?.reality ?? []).map((step) => ({
        id: step.id,
        name: step.name,
        functionUnit: step.functionUnit,
        systems: step.systems,
        labelOverride: step.labelOverride,
      })),
    [report],
  );

  const askObjectives = useMemo(
    () =>
      (report?.objectives ?? []).map((row) => ({
        id: row.id,
        functionUnit: row.functionUnit,
        goals: row.goals,
        gaps: row.gaps,
        ambitions: row.ambitions,
        implementingStepIds: row.implementingStepIds,
      })),
    [report],
  );

  const handleAskAnswer = useAskProcessMutations({
    engagementId,
    streamType: activeStream,
    author: {
      authorId: "ask",
      authorName: "Ask",
      role: "consultant",
    },
    onFreeText: async (prompt, answer) => {
      await commentService.add({
        engagementId,
        streamType: activeStream,
        authorId: "ask",
        authorName: "Ask",
        role: "consultant",
        targetType: "bpmn_element",
        targetId: prompt.artefactId,
        targetLabel: prompt.artefactLabel,
        functionUnit: undefined,
        body: answer.freeText || prompt.question,
        resolved: false,
      });
      setFlash("Parked to review queue");
    },
    onAfterMutation: async () => {
      setFlash("Saved — reality updated");
      await Promise.all([load(), reloadInventory()]);
    },
  });

  const handleAskPark = useCallback(
    async (prompt: AskPrompt, note: string): Promise<void> => {
      await commentService.add({
        engagementId,
        streamType: activeStream,
        authorId: "ask",
        authorName: "Ask",
        role: "consultant",
        targetType: "bpmn_element",
        targetId: prompt.artefactId,
        targetLabel: prompt.artefactLabel,
        functionUnit: undefined,
        body: note,
        resolved: false,
      });
      setFlash("Parked to review queue");
    },
    [engagementId, activeStream],
  );

  const ask = useAskSession({
    engagementId,
    streamType: activeStream,
    steps: askSteps,
    objectives: askObjectives,
    selectedStepId,
    unlinkedToObjectives: report?.diff.unlinkedToObjectives,
    onAnswer: handleAskAnswer,
    onPark: handleAskPark,
  });

  useEffect(() => {
    if (!flash) {
      return;
    }
    const t = window.setTimeout(() => setFlash(null), 2500);
    return () => window.clearTimeout(t);
  }, [flash]);

  const changedSet = useMemo(
    () => new Set(report?.diff.changedStepIds ?? []),
    [report],
  );
  const addedSet = useMemo(
    () => new Set(report?.diff.addedStepIds ?? []),
    [report],
  );
  const highlightSet = useMemo(
    () => new Set(highlightStepIds),
    [highlightStepIds],
  );

  const onSelectObjective = (row: RealityObjectiveRow): void => {
    setSelectedObjectiveId(row.id);
    setHighlightStepIds(row.implementingStepIds);
  };

  if (loadedStreams.length === 0) {
    return (
      <NoBaselinesEmptyState
        engagementId={engagementId}
        description="Load a value stream baseline, then compare industry template to enterprise reality and objectives."
      />
    );
  }

  if (loading || loadKind !== "ok") {
    return (
      <WorkspaceLoadSwitch
        loading={loading}
        kind={loadKind}
        onRetry={() => void load()}
        loadingFallback={
          <div className="flex items-center gap-2 rounded-lg border border-border bg-card p-8 text-sm text-muted-foreground">
            <Loader2 className="size-4 animate-spin" />
            Loading Reality ↔ Objectives…
          </div>
        }
      />
    );
  }

  return (
    <div className="mx-auto flex max-w-[1600px] flex-col gap-4">
      <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <StreamChipBar
          streams={loadedStreams}
          active={activeStream}
          streamDisplays={streamDisplays}
          onSelect={setActiveStream}
        />
        <div className="flex flex-wrap gap-2">
          <Link
            href={`/engagements/${engagementId}/workshop`}
            className={cn(
              buttonVariants({ variant: "outline", size: "sm" }),
              "gap-1.5",
            )}
          >
            <Presentation className="size-4" />
            Present this stream
          </Link>
          <Link
            href={`/engagements/${engagementId}/alignment`}
            className={cn(buttonVariants({ variant: "outline", size: "sm" }))}
          >
            Alignment detail
          </Link>
          <Button
            size="sm"
            variant="ghost"
            disabled={loading}
            onClick={() => void load()}
          >
            Refresh
          </Button>
        </div>
      </div>

      {report ? (
        <div className="flex flex-wrap items-center gap-4 rounded-lg border border-border bg-card px-4 py-3 text-sm">
          <div>
            <span className="text-muted-foreground">Capture completeness </span>
            <span className="font-semibold tabular-nums">
              {report.alignment.streamScore}
            </span>
          </div>
          <div>
            {report.diff.teleologyRecorded ? (
              <>
                <span className="text-muted-foreground">
                  Steps with weak teleology link{" "}
                </span>
                <span className="font-semibold tabular-nums">
                  {report.diff.unlinkedToObjectives}
                </span>
              </>
            ) : (
              <span className="text-muted-foreground">No teleology yet</span>
            )}
          </div>
          <div className="text-muted-foreground">
            {report.diff.customised
              ? `Diff: +${report.diff.addedStepIds.length} / −${report.diff.removedStepIds.length} / Δ${report.diff.changedStepIds.length}`
              : "Not customised"}
          </div>
          {flash ? (
            <span className="font-medium text-status-success-foreground">
              {flash}
            </span>
          ) : null}
        </div>
      ) : null}

      {report ? (
        <div className="flex flex-col gap-4 xl:flex-row">
          <div className="grid min-w-0 flex-1 gap-4 xl:grid-cols-3">
          <Pane
            title="Baseline"
            subtitle="Industry template from disk"
            count={report.baseline.length}
          >
            {report.baseline.map((step) => (
              <StepRow
                key={step.id}
                step={step}
                badge={
                  report.diff.removedStepIds.includes(step.id)
                    ? "removed"
                    : undefined
                }
              />
            ))}
          </Pane>

          <Pane
            title="Enterprise reality"
            subtitle={
              report.diff.customised
                ? "Current customized process"
                : "Baseline, not yet customised"
            }
            count={report.reality.length}
          >
            {report.reality.map((step) => (
              <StepRow
                key={step.id}
                step={step}
                href={`/engagements/${engagementId}/streams/${activeStream}/process`}
                highlighted={
                  highlightSet.has(step.id) || selectedStepId === step.id
                }
                onSelect={() => {
                  setSelectedStepId(step.id);
                  setHighlightStepIds([step.id]);
                }}
                badge={
                  addedSet.has(step.id)
                    ? "added"
                    : changedSet.has(step.id)
                      ? "changed"
                      : undefined
                }
              />
            ))}
          </Pane>

          <Pane
            title="Objectives"
            subtitle="Teleology goals / gaps / ambitions"
            count={report.objectives.length}
          >
            {report.objectives.length === 0 ? (
              <p className="px-3 py-2 text-xs text-muted-foreground">
                No teleology rows yet.{" "}
                <Link
                  href={`/engagements/${engagementId}/teleology`}
                  className="underline"
                >
                  Capture objectives
                </Link>
              </p>
            ) : (
              report.objectives.map((row) => (
                <ObjectiveRow
                  key={row.id}
                  row={row}
                  selected={selectedObjectiveId === row.id}
                  onSelect={() => onSelectObjective(row)}
                />
              ))
            )}
          </Pane>
          </div>
          <AskPanel
            inventory={inventory}
            mode={ask.mode}
            setMode={ask.setMode}
            current={ask.current}
            queue={ask.queue}
            remaining={ask.remaining}
            error={ask.error}
            busy={ask.busy}
            onSkip={ask.skip}
            onPark={() => void ask.park()}
            onAnswer={(answer) => void ask.answer(answer)}
            onSelectQueueItem={ask.selectIndex}
          />
        </div>
      ) : null}
    </div>
  );
}

function Pane({
  title,
  subtitle,
  count,
  children,
}: {
  title: string;
  subtitle: string;
  count: number;
  children: React.ReactNode;
}): React.ReactNode {
  return (
    <section className="flex min-h-[420px] flex-col rounded-lg border border-border bg-card">
      <header className="border-b border-border px-4 py-3">
        <p className="text-sm font-medium">{title}</p>
        <p className="text-xs text-muted-foreground">
          {subtitle} · {count}
        </p>
      </header>
      <div className="flex-1 space-y-1 overflow-y-auto p-2">{children}</div>
    </section>
  );
}

function StepRow({
  step,
  href,
  highlighted,
  badge,
  onSelect,
}: {
  step: RealityStep;
  href?: string;
  highlighted?: boolean;
  badge?: "added" | "removed" | "changed";
  onSelect?: () => void;
}): React.ReactNode {
  const label = step.labelOverride || step.name;
  const body = (
    <div
      className={cn(
        "rounded-md px-3 py-2 text-sm transition-colors",
        highlighted && "bg-primary/10 ring-1 ring-primary/30",
        !highlighted && "hover:bg-muted/50",
      )}
    >
      <div className="flex items-start justify-between gap-2">
        <span className="font-medium leading-snug">{label}</span>
        {badge ? (
          <span className="shrink-0 text-[10px] uppercase tracking-wide text-muted-foreground">
            {badge}
          </span>
        ) : null}
      </div>
      <p className="mt-0.5 text-xs text-muted-foreground">
        {step.functionUnit ?? "untagged"}
        {step.systems.length > 0 ? ` · ${step.systems.join(", ")}` : ""}
      </p>
    </div>
  );
  if (onSelect) {
    return (
      <button type="button" className="w-full text-left" onClick={onSelect}>
        {body}
      </button>
    );
  }
  if (href) {
    return <Link href={href}>{body}</Link>;
  }
  return body;
}

function ObjectiveRow({
  row,
  selected,
  onSelect,
}: {
  row: RealityObjectiveRow;
  selected: boolean;
  onSelect: () => void;
}): React.ReactNode {
  const preview =
    row.goals[0] || row.gaps[0] || row.ambitions[0] || "Empty objectives row";
  return (
    <button
      type="button"
      onClick={onSelect}
      className={cn(
        "w-full rounded-md px-3 py-2 text-left text-sm transition-colors",
        selected && "bg-primary/10 ring-1 ring-primary/30",
        !selected && "hover:bg-muted/50",
      )}
    >
      <p className="font-medium leading-snug">{preview}</p>
      <p className="mt-0.5 text-xs text-muted-foreground">
        {row.functionUnit ?? "stream-wide"} · {row.implementingStepIds.length}{" "}
        step(s) · {row.approvalStatus}
      </p>
    </button>
  );
}
