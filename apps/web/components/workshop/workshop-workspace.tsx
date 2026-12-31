"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import {
  ChevronLeft,
  ChevronRight,
  ListOrdered,
  MessageCircleQuestion,
  NotebookPen,
  X,
} from "lucide-react";
import { alignmentService } from "@/lib/api/alignment-service";
import { ontologyService } from "@/lib/api/ontology-service";
import { realityService } from "@/lib/api/reality-service";
import {
  runWorkspaceLoad,
  type WorkspaceLoadKind,
} from "@/lib/api/workspace-load";
import { WorkspaceLoadSwitch } from "@/components/engagements/workspace-load-switch";
import { streamMetaFor } from "@/lib/constants/value-streams";
import { streamIsEnabled } from "@/lib/scope/stream-scope";
import { actorIdentityFromSession } from "@/lib/auth/session";
import { useRole } from "@/lib/context/role-context";
import { tagFailure } from "@/lib/inventory/inventory";
import { useInventory } from "@/lib/inventory/use-inventory";
import {
  commentService,
  processService,
} from "@/lib/services/process-service";
import { teleologyService } from "@/lib/services/teleology-service";
import { extractTasksFromXml } from "@/lib/mock/process-store";
import type {
  ApplicationTagChange,
  AlignmentReport,
  Engagement,
  ProcessComment,
  RealityReport,
} from "@/lib/types";
import {
  slideLabel,
  type WorkshopSlide,
  type WorkshopStreamData,
} from "@/lib/workshop/types";
import { workshopKeyIntent } from "@/lib/workshop/key-intent";
import {
  nextOpenRail,
  railVisibilityClass,
  type WorkshopRail,
} from "@/lib/workshop/rails";
import {
  EMPTY_SESSION_PLAN,
  objectivesForPlan,
  planStreams,
  sessionPlanLabel,
  slidesForPlan,
  type SessionPlan,
} from "@/lib/workshop/session-plan";
import { ParkingLotPanel } from "@/components/workshop/parking-lot-panel";
import { SessionPrepare } from "@/components/workshop/session-prepare";
import { AskPanel } from "@/components/ask/ask-panel";
import { NoBaselinesEmptyState } from "@/components/streams/no-baselines-empty-state";
import type { AskAnswer, AskPrompt } from "@/lib/ask/types";
import { useAskSession } from "@/lib/ask/use-ask-session";
import {
  IntroSlide,
  OntologySlide,
  StepSlide,
  StreamIntroSlide,
  TeleologySlide,
  WrapupSlide,
} from "@/components/workshop/workshop-slides";
import { Button, buttonVariants } from "@/components/ui/button";
import { cn } from "@/lib/utils";

const PARKING_LOT_TARGET = "workshop-parking-lot";

interface WorkshopWorkspaceProps {
  engagement: Engagement;
}

export function WorkshopWorkspace({
  engagement,
}: WorkshopWorkspaceProps): React.ReactNode {
  const { role, session, canEditAll, canEditElement } = useRole();
  const [streams, setStreams] = useState<WorkshopStreamData[]>([]);
  const [alignment, setAlignment] = useState<AlignmentReport | null>(null);
  const [realityByStream, setRealityByStream] = useState<
    Partial<Record<string, RealityReport>>
  >({});
  const [loading, setLoading] = useState(true);
  const [loadKind, setLoadKind] = useState<WorkspaceLoadKind>("ok");
  const [slideIndex, setSlideIndex] = useState(0);
  const [plan, setPlan] = useState<SessionPlan>(EMPTY_SESSION_PLAN);
  const [started, setStarted] = useState(false);
  // F16: at most one rail is opened by hand, and an opened rail is on screen
  // at every width. `null` is "nobody asked" — each rail then keeps its own
  // breakpoint default. The rule itself is in lib/workshop/rails.ts.
  const [openRail, setOpenRail] = useState<WorkshopRail | null>(null);
  const [busy, setBusy] = useState(false);
  const [persistError, setPersistError] = useState<string | null>(null);
  const { inventory, reloadInventory } = useInventory(engagement.id);

  const toggleRail = useCallback((rail: WorkshopRail): void => {
    setOpenRail((opened) => nextOpenRail(opened, rail));
  }, []);

  const loadedStreamTypes = useMemo(
    () =>
      engagement.valueStreams
        .filter((stream) => streamIsEnabled(stream) && stream.baselineLoaded)
        .map((stream) => stream.type),
    [engagement],
  );

  const loadData = useCallback(async (): Promise<void> => {
    setLoading(true);
    await runWorkspaceLoad(async () => {
      const teleology = await teleologyService.getMatrix(engagement.id);

      const streamBundles = await Promise.all(
        loadedStreamTypes.map(async (streamType) => {
          const [state, graph, comments] = await Promise.all([
            processService.load(engagement.id, streamType, engagement.industry),
            ontologyService.getGraph(engagement.id, streamType),
            commentService.list(engagement.id, streamType),
          ]);
          const reality = await realityService.getReport(engagement.id, streamType);
          const changed = new Set(reality?.diff.changedStepIds ?? []);
          const added = new Set(reality?.diff.addedStepIds ?? []);
          const tasks = extractTasksFromXml(state.bpmnXml).map((task) => {
            const meta = state.elementMeta[task.id] ?? {};
            return {
              id: task.id,
              name: task.name,
              functionUnit: meta.functionUnit,
              systems: meta.systems ?? [],
              labelOverride: meta.label,
              differsFromBaseline: changed.has(task.id) || added.has(task.id),
            };
          });
          const stream: WorkshopStreamData = {
            streamType,
            approvalStatus:
              engagement.valueStreams.find((s) => s.type === streamType)
                ?.approvalStatus ?? "draft",
            tasks,
            classes: graph?.classes ?? [],
            teleologyRows:
              teleology?.rows.filter((row) => row.streamType === streamType) ??
              [],
            comments,
          };
          return { stream, reality };
        }),
      );

      setStreams(streamBundles.map((bundle) => bundle.stream));
      setRealityByStream(
        Object.fromEntries(
          streamBundles
            .filter((bundle) => bundle.reality)
            .map((bundle) => [bundle.stream.streamType, bundle.reality]),
        ) as Partial<Record<string, RealityReport>>,
      );
      setAlignment(await alignmentService.getReport(engagement.id));
    }, setLoadKind);
    setLoading(false);
  }, [engagement, loadedStreamTypes]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const attendees = useMemo(
    () =>
      engagement.participants.map((person) => ({
        userId: person.userId,
        displayName: person.displayName,
        functionUnits: person.functionUnits ?? [],
      })),
    [engagement.participants],
  );
  const decision = useMemo(
    () => planStreams(streams, plan, attendees),
    [streams, plan, attendees],
  );
  const planLabel = sessionPlanLabel(plan, attendees);
  const slides = useMemo(
    () => slidesForPlan({ streams, alignment }, plan, attendees),
    [streams, alignment, plan, attendees],
  );
  const slide = slides[Math.min(slideIndex, slides.length - 1)];

  const goTo = useCallback(
    (index: number): void => {
      setSlideIndex(Math.max(0, Math.min(index, slides.length - 1)));
    },
    [slides.length],
  );

  useEffect(() => {
    const handler = (event: KeyboardEvent): void => {
      if (!started) {
        return;
      }
      const target = event.target instanceof Element ? event.target : null;
      const intent = workshopKeyIntent(event.key, target);
      if (!intent) {
        return;
      }
      event.preventDefault();
      if (intent === "next") {
        setSlideIndex((current) => Math.min(current + 1, slides.length - 1));
        return;
      }
      setSlideIndex((current) => Math.max(current - 1, 0));
    };
    window.addEventListener("keydown", handler);
    return () => window.removeEventListener("keydown", handler);
  }, [slides.length, started]);

  const activeStreamType: string | null =
    slide && "streamType" in slide ? slide.streamType : null;

  const parkingLotNotes: ProcessComment[] = useMemo(
    () =>
      streams
        .flatMap((stream) => stream.comments)
        .filter((comment) => comment.targetId === PARKING_LOT_TARGET)
        .sort(
          (a, b) =>
            new Date(b.createdAt).getTime() - new Date(a.createdAt).getTime(),
        ),
    [streams],
  );

  const applyComment = (comment: ProcessComment): void => {
    setStreams((current) =>
      current.map((stream) =>
        stream.streamType === comment.streamType
          ? { ...stream, comments: [...stream.comments, comment] }
          : stream,
      ),
    );
  };

  const handleAddParkingNote = async (body: string): Promise<void> => {
    const streamType = activeStreamType ?? loadedStreamTypes[0];
    if (!streamType) {
      return;
    }
    setBusy(true);
    setPersistError(null);
    try {
      const actor = actorIdentityFromSession(session, role);
      const comment = await commentService.add({
        engagementId: engagement.id,
        streamType,
        authorId: actor.id,
        authorName: actor.name,
        role,
        targetType: "bpmn_element",
        targetId: PARKING_LOT_TARGET,
        targetLabel: "Workshop parking lot",
        body,
        resolved: false,
      });
      applyComment(comment);
    } catch (error: unknown) {
      setPersistError(
        error instanceof Error ? error.message : "Could not save.",
      );
    }
    setBusy(false);
  };

  const handleStepComment = async (
    taskId: string,
    taskName: string,
    body: string,
  ): Promise<void> => {
    if (!activeStreamType) {
      return;
    }
    setBusy(true);
    setPersistError(null);
    try {
      const actor = actorIdentityFromSession(session, role);
      const comment = await commentService.add({
        engagementId: engagement.id,
        streamType: activeStreamType,
        authorId: actor.id,
        authorName: actor.name,
        role,
        targetType: "bpmn_element",
        targetId: taskId,
        targetLabel: taskName,
        body,
        resolved: false,
      });
      applyComment(comment);
    } catch (error: unknown) {
      setPersistError(
        error instanceof Error ? error.message : "Could not save.",
      );
    }
    setBusy(false);
  };

  const handleRetag = async (
    taskId: string,
    unit: string | undefined,
  ): Promise<void> => {
    if (!activeStreamType) {
      return;
    }
    const currentTask = streams
      .find((s) => s.streamType === activeStreamType)
      ?.tasks.find((t) => t.id === taskId);
    if (!canEditElement(currentTask?.functionUnit)) {
      return;
    }
    if (unit !== undefined && !canEditElement(unit)) {
      return;
    }
    setBusy(true);
    setPersistError(null);
    try {
      await processService.setFunctionUnit(
        engagement.id,
        activeStreamType,
        taskId,
        unit,
      );
      setStreams((current) =>
        current.map((stream) =>
          stream.streamType === activeStreamType
            ? {
                ...stream,
                tasks: stream.tasks.map((task) =>
                  task.id === taskId
                    ? { ...task, functionUnit: unit, differsFromBaseline: true }
                    : task,
                ),
              }
            : stream,
        ),
      );
    } catch (error: unknown) {
      setPersistError(
        error instanceof Error ? error.message : "Could not save.",
      );
    }
    setBusy(false);
  };

  /** Resolves to why the step's applications were not changed, or null. */
  const handleTag = async (
    taskId: string,
    change: ApplicationTagChange,
  ): Promise<string | null> => {
    const currentTask = streams
      .find((s) => s.streamType === activeStreamType)
      ?.tasks.find((t) => t.id === taskId);
    if (!activeStreamType || !canEditElement(currentTask?.functionUnit)) {
      return "Not saved: you cannot edit this step.";
    }
    setBusy(true);
    try {
      const next = await processService.tagApplications(
        engagement.id,
        activeStreamType,
        taskId,
        change,
      );
      // First, so a new application's name is there when its id is.
      await reloadInventory();
      const systems = next.elementMeta[taskId]?.systems ?? [];
      setStreams((current) =>
        current.map((stream) =>
          stream.streamType === activeStreamType
            ? {
                ...stream,
                tasks: stream.tasks.map((task) =>
                  task.id === taskId
                    ? { ...task, systems, differsFromBaseline: true }
                    : task,
                ),
              }
            : stream,
        ),
      );
      return null;
    } catch (error: unknown) {
      void reloadInventory();
      return tagFailure(error);
    } finally {
      setBusy(false);
    }
  };

  const handleSetLabel = async (
    taskId: string,
    label: string,
  ): Promise<void> => {
    if (!activeStreamType) {
      return;
    }
    const currentTask = streams
      .find((s) => s.streamType === activeStreamType)
      ?.tasks.find((t) => t.id === taskId);
    if (!canEditElement(currentTask?.functionUnit)) {
      return;
    }
    setBusy(true);
    setPersistError(null);
    try {
      await processService.setLabel(
        engagement.id,
        activeStreamType,
        taskId,
        label.trim() || null,
      );
      setStreams((current) =>
        current.map((stream) =>
          stream.streamType === activeStreamType
            ? {
                ...stream,
                tasks: stream.tasks.map((task) =>
                  task.id === taskId
                    ? {
                        ...task,
                        labelOverride: label.trim() || undefined,
                        differsFromBaseline: true,
                      }
                    : task,
                ),
              }
            : stream,
        ),
      );
    } catch (error: unknown) {
      setPersistError(
        error instanceof Error ? error.message : "Could not save.",
      );
    }
    setBusy(false);
  };

  const askStreamType =
    activeStreamType ?? decision.streams[0]?.streamType ?? loadedStreamTypes[0] ?? "o2c";
  const askStream = decision.streams.find((s) => s.streamType === askStreamType);
  const askSteps = useMemo(
    () =>
      (askStream?.tasks ?? []).map((task) => ({
        id: task.id,
        name: task.name,
        functionUnit: task.functionUnit,
        systems: task.systems,
        labelOverride: task.labelOverride,
      })),
    [askStream],
  );
  const askObjectives = useMemo(() => {
    const scopedIds = new Set((askStream?.tasks ?? []).map((task) => task.id));
    return objectivesForPlan(
      (realityByStream[askStreamType]?.objectives ?? []).map((row) => ({
        id: row.id,
        functionUnit: row.functionUnit,
        goals: row.goals,
        gaps: row.gaps,
        ambitions: row.ambitions,
        implementingStepIds: row.implementingStepIds,
      })),
      scopedIds,
      decision.units,
    );
  }, [realityByStream, askStreamType, askStream, decision.units]);

  const selectedStepId =
    slide && slide.kind === "step" ? slide.taskId : null;

  const handleAskAnswer = useCallback(
    async (prompt: AskPrompt, answer: AskAnswer): Promise<void> => {
      setPersistError(null);
      try {
        const actor = actorIdentityFromSession(session, role);
        if (answer.freeText || prompt.answerKind === "free_text") {
          const comment = await commentService.add({
            engagementId: engagement.id,
            streamType: askStreamType,
            authorId: actor.id,
            authorName: actor.name,
            role,
            targetType: "bpmn_element",
            targetId: PARKING_LOT_TARGET,
            targetLabel: "Workshop parking lot",
            body: answer.freeText || `Parked: ${prompt.question}`,
            resolved: false,
          });
          applyComment(comment);
          return;
        }
        if (prompt.artefactType !== "bpmn_step") {
          throw new Error("Answer applies to a process step");
        }
        if (answer.functionUnit !== undefined) {
          await handleRetag(prompt.artefactId, answer.functionUnit ?? undefined);
        }
        if (answer.systems) {
          const failure = await handleTag(prompt.artefactId, {
            systems: answer.systems,
          });
          if (failure) {
            throw new Error(failure);
          }
        }
        if (answer.label !== undefined && answer.label) {
          await handleSetLabel(prompt.artefactId, answer.label);
        }
      } catch (error: unknown) {
        setPersistError(
          error instanceof Error ? error.message : "Could not save.",
        );
        throw error;
      }
    },
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [askStreamType, engagement.id, role],
  );

  const handleAskPark = useCallback(
    async (prompt: AskPrompt, note: string): Promise<void> => {
      setPersistError(null);
      try {
        const actor = actorIdentityFromSession(session, role);
        const comment = await commentService.add({
          engagementId: engagement.id,
          streamType: askStreamType,
          authorId: actor.id,
          authorName: actor.name,
          role,
          targetType: "bpmn_element",
          targetId: PARKING_LOT_TARGET,
          targetLabel: "Workshop parking lot",
          body: note,
          resolved: false,
        });
        applyComment(comment);
      } catch (error: unknown) {
        setPersistError(
          error instanceof Error ? error.message : "Could not save.",
        );
        throw error;
      }
    },
    [askStreamType, engagement.id, role],
  );

  const ask = useAskSession({
    engagementId: engagement.id,
    streamType: askStreamType,
    steps: askSteps,
    objectives: askObjectives,
    selectedStepId,
    onAnswer: handleAskAnswer,
    onPark: handleAskPark,
  });

  if (loading || loadKind !== "ok") {
    return (
      <WorkspaceLoadSwitch
        loading={loading}
        kind={loadKind}
        onRetry={() => void loadData()}
        loadingFallback={
          <div className="flex min-h-screen items-center justify-center bg-background">
            <p className="text-sm text-muted-foreground">
              Preparing workshop session…
            </p>
          </div>
        }
      />
    );
  }

  if (loadedStreamTypes.length === 0) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-background p-6">
        <NoBaselinesEmptyState
          engagementId={engagement.id}
          title="Nothing to present yet"
          description="Load at least one value stream baseline before running a workshop."
        />
      </div>
    );
  }

  if (!started || decision.status !== "ready") {
    return (
      <div className="flex min-h-screen flex-col bg-background">
        <header className="flex shrink-0 items-center gap-3 border-b border-border px-4 py-2.5">
          <p className="text-sm font-medium">{engagement.client}</p>
          <div className="ml-auto">
            <Link
              href={`/engagements/${engagement.id}`}
              className={cn(
                buttonVariants({ variant: "ghost", size: "sm" }),
                "gap-1.5",
              )}
            >
              <X className="size-4" />
              Exit
            </Link>
          </div>
        </header>
        <SessionPrepare
          tasks={streams.flatMap((stream) => stream.tasks)}
          attendees={attendees}
          plan={plan}
          onPlan={setPlan}
          decision={decision}
          onStart={() => {
            setSlideIndex(0);
            setStarted(true);
          }}
        />
      </div>
    );
  }

  const currentStream = activeStreamType
    ? (decision.streams.find((stream) => stream.streamType === activeStreamType) ??
      null)
    : null;

  return (
    <div className="flex h-screen flex-col bg-background">
      {/* Top bar */}
      <header className="flex shrink-0 items-center gap-3 border-b border-border px-4 py-2.5">
        <p className="text-sm font-medium">{engagement.client}</p>
        <span className="text-xs text-muted-foreground">
          Workshop · {slideLabel(slide)}
          {activeStreamType
            ? ` · ${streamMetaFor(activeStreamType).shortLabel}`
            : ""}
        </span>
        <div className="ml-auto flex items-center gap-2">
          <span
            className="max-w-xs truncate text-xs tabular-nums text-muted-foreground"
            title={planLabel}
          >
            {slideIndex + 1} / {slides.length} in this session
          </span>
          <Button size="sm" variant="outline" onClick={() => setStarted(false)}>
            Change plan
          </Button>
          <Button
            size="sm"
            variant={openRail === "agenda" ? "default" : "outline"}
            className="gap-1.5"
            aria-pressed={openRail === "agenda"}
            onClick={() => toggleRail("agenda")}
          >
            <ListOrdered className="size-4" />
            Agenda
          </Button>
          <Button
            size="sm"
            variant={openRail === "ask" ? "default" : "outline"}
            className="gap-1.5"
            aria-pressed={openRail === "ask"}
            onClick={() => toggleRail("ask")}
          >
            <MessageCircleQuestion className="size-4" />
            Ask
            {ask.remaining > 0 ? ` (${ask.remaining})` : ""}
          </Button>
          <Button
            size="sm"
            variant={openRail === "parkingLot" ? "default" : "outline"}
            className="gap-1.5"
            aria-pressed={openRail === "parkingLot"}
            onClick={() => toggleRail("parkingLot")}
          >
            <NotebookPen className="size-4" />
            Parking lot
            {parkingLotNotes.length > 0 ? ` (${parkingLotNotes.length})` : ""}
          </Button>
          <Link
            href={`/engagements/${engagement.id}`}
            className={cn(
              buttonVariants({ variant: "ghost", size: "sm" }),
              "gap-1.5",
            )}
          >
            <X className="size-4" />
            Exit
          </Link>
        </div>
      </header>

      {persistError ? (
        <p className="border-b border-border px-4 py-2 text-sm text-muted-foreground">
          {persistError}
        </p>
      ) : null}

      {/* Progress strip */}
      <div className="flex h-1 shrink-0">
        {slides.map((item, index) => (
          <button
            key={`${item.kind}-${index}`}
            type="button"
            aria-label={`Go to slide ${index + 1}`}
            className={cn(
              "flex-1 transition-colors",
              index <= slideIndex ? "bg-primary" : "bg-muted",
            )}
            onClick={() => goTo(index)}
          />
        ))}
      </div>

      <div className="flex min-h-0 flex-1">
        {/* Agenda rail */}
        <aside
          className={cn(
            "w-56 shrink-0 overflow-auto border-r border-border p-3",
            railVisibilityClass("agenda", openRail),
          )}
        >
          <p className="px-1 pb-2 text-xs font-medium uppercase tracking-wide text-muted-foreground">
            Agenda
          </p>
          <p className="px-1 pb-2 text-xs text-muted-foreground">{planLabel}</p>
          {decision.omitted.map((type) => (
            <p key={type} className="px-1 pb-2 text-xs text-muted-foreground">
              {streamMetaFor(type).label}{" "}
              has no step in this plan.
            </p>
          ))}
          <ul className="space-y-0.5">
            {slides.map((item, index) => {
              const active = index === slideIndex;
              const label =
                item.kind === "step"
                  ? (streams
                      .find(
                        (s) =>
                          "streamType" in item &&
                          s.streamType === item.streamType,
                      )
                      ?.tasks.find((t) => t.id === item.taskId)?.name ??
                    slideLabel(item))
                  : item.kind === "stream-intro"
                    ? streamMetaFor(item.streamType).label
                    : slideLabel(item);
              return (
                <li key={`agenda-${index}`}>
                  <button
                    type="button"
                    className={cn(
                      "w-full truncate rounded-md px-2 py-1.5 text-left text-xs transition-colors",
                      active
                        ? "bg-primary/10 font-medium text-primary"
                        : "text-muted-foreground hover:bg-muted/40",
                      item.kind === "step" && "pl-5",
                    )}
                    onClick={() => goTo(index)}
                  >
                    {label}
                  </button>
                </li>
              );
            })}
          </ul>
        </aside>

        {/* Stage */}
        <main className="flex min-w-0 flex-1 items-center justify-center overflow-auto p-6 lg:p-10">
          {slide.kind === "intro" ? (
            <IntroSlide engagement={engagement} streams={streams} />
          ) : null}
          {slide.kind === "stream-intro" && currentStream ? (
            <StreamIntroSlide stream={currentStream} />
          ) : null}
          {slide.kind === "step" && currentStream ? (
            (() => {
              const task = currentStream.tasks.find(
                (item) => item.id === slide.taskId,
              );
              return task ? (
                <StepSlide
                  stream={currentStream}
                  task={task}
                  stepIndex={slide.stepIndex}
                  canEdit={canEditElement(task.functionUnit)}
                  canEditAll={canEditAll}
                  busy={busy}
                  objectiveChips={(
                    realityByStream[currentStream.streamType]?.objectives ?? []
                  )
                    .filter(
                      (row) =>
                        row.implementingStepIds.includes(task.id) ||
                        (task.functionUnit != null &&
                          row.functionUnit === task.functionUnit),
                    )
                    .flatMap((row) => [
                      ...row.goals.map((g) => ({ kind: "goal" as const, text: g })),
                      ...row.gaps.map((g) => ({ kind: "gap" as const, text: g })),
                    ])
                    .slice(0, 6)}
                  onRetag={(taskId, unit) => void handleRetag(taskId, unit)}
                  inventory={inventory}
                  onTag={handleTag}
                  onReloadInventory={() => void reloadInventory()}
                  onSetLabel={(taskId, label) =>
                    void handleSetLabel(taskId, label)
                  }
                  onComment={(taskId, taskName, body) =>
                    void handleStepComment(taskId, taskName, body)
                  }
                />
              ) : null;
            })()
          ) : null}
          {slide.kind === "ontology" && currentStream ? (
            <OntologySlide stream={currentStream} />
          ) : null}
          {slide.kind === "teleology" && currentStream ? (
            <TeleologySlide stream={currentStream} />
          ) : null}
          {slide.kind === "wrapup" ? (
            <WrapupSlide alignment={alignment} />
          ) : null}
        </main>

        <aside
          className={cn(
            "w-80 shrink-0 overflow-hidden border-l border-border p-3",
            railVisibilityClass("ask", openRail),
          )}
        >
          <AskPanel
            inventory={inventory}
            mode={ask.mode}
            setMode={ask.setMode}
            current={ask.current}
            queue={ask.queue}
            remaining={ask.remaining}
            error={ask.error}
            busy={ask.busy || busy}
            onSkip={ask.skip}
            onPark={() => void ask.park()}
            onAnswer={(answer) => void ask.answer(answer)}
            onSelectQueueItem={ask.selectIndex}
          />
        </aside>

        {/* Parking lot rail */}
        <aside
          className={cn(
            "w-80 shrink-0 overflow-hidden border-l border-border p-3",
            railVisibilityClass("parkingLot", openRail),
          )}
        >
          <ParkingLotPanel
            notes={parkingLotNotes}
            busy={busy}
            onAdd={(body) => void handleAddParkingNote(body)}
          />
        </aside>
      </div>

      {/* Bottom navigation */}
      <footer className="flex shrink-0 items-center justify-between border-t border-border px-4 py-2.5">
        <Button
          size="sm"
          variant="outline"
          className="gap-1.5"
          disabled={slideIndex === 0}
          onClick={() => goTo(slideIndex - 1)}
        >
          <ChevronLeft className="size-4" />
          Back
        </Button>
        <p className="text-xs text-muted-foreground">
          Use ← → arrow keys to navigate
        </p>
        <Button
          size="sm"
          className="gap-1.5"
          disabled={slideIndex === slides.length - 1}
          onClick={() => goTo(slideIndex + 1)}
        >
          Next
          <ChevronRight className="size-4" />
        </Button>
      </footer>
    </div>
  );
}
