"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Filter, Loader2, Save, Sparkles } from "lucide-react";
import dynamic from "next/dynamic";
import type { BpmnEditorHandle } from "@/components/bpmn/bpmn-editor";
import {
  BpmnEditProposalsPanel,
  getProposalKey,
} from "@/components/process/bpmn-edit-proposals-panel";
import { FunctionTagPanel } from "@/components/bpmn/function-tag-panel";
import { ApplicationTagPanel } from "@/components/inventory/application-tag-panel";
import { BpmnTaskList } from "@/components/bpmn/bpmn-task-list";
import { CommentThread } from "@/components/comments/comment-thread";
import { GapSuggestionsDrawer } from "@/components/ai/gap-suggestions-drawer";
import { SystemCoverageMatrix } from "@/components/process/system-coverage-matrix";
import { StreamTabs } from "@/components/streams/stream-tabs";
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
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { notifyWizardProgressChanged } from "@/lib/constants/navigation";
import { resolveEnterpriseFunctions } from "@/lib/constants/function-units";
import { useRole } from "@/lib/context/role-context";
import {
  applicationName,
  stillOffered,
  tagFailure,
} from "@/lib/inventory/inventory";
import { useInventory } from "@/lib/inventory/use-inventory";
import type { BpmnEditProposal } from "@/lib/api/agent-service";
import { agentService } from "@/lib/api/agent-service";
import {
  aiGapService,
  processService,
} from "@/lib/services/process-service";
import { primaryBeforeDraft } from "@/lib/primary-before-draft";
import { BackendApiError } from "@/lib/api/backend";
import {
  createXmlSaveCoalescer,
  type XmlRestore,
  type XmlSaveCoalescer,
} from "@/lib/process/xml-save-coalesce";
import { processModelService } from "@/lib/api/process-model-service";
import {
  runWorkspaceLoad,
  workspaceKindForPayload,
  type WorkspaceLoadKind,
} from "@/lib/api/workspace-load";
import { WorkspaceLoadSwitch } from "@/components/engagements/workspace-load-switch";
import type {
  ParticipatingFunctionsBreakdown,
  StreamDisplayInfo,
} from "@/lib/process/current-flow-model";
import { deriveParticipatingFunctions } from "@/lib/process/current-flow-model";
import type {
  AiGapSuggestion,
  ApplicationTagChange,
  EnterpriseFunction,
  FunctionalUnit,
  ProcessState,
} from "@/lib/types";
import { cn } from "@/lib/utils";

const BpmnEditor = dynamic(
  () =>
    import("@/components/bpmn/bpmn-editor").then((module) => module.BpmnEditor),
  {
    ssr: false,
    loading: () => (
      <div className="flex min-h-[420px] items-center justify-center rounded-lg border border-border bg-card text-sm text-muted-foreground">
        Loading BPMN editor…
      </div>
    ),
  },
);

type InspectorTab = "tag" | "steps" | "notes";
type BannerState = {
  variant: "info" | "success" | "warning" | "error";
  message: string;
  /** Plan S15 — F9. A refused stale write needs a way back, not just a word. */
  actionLabel?: string;
  onAction?: () => void;
} | null;

interface ProcessWorkspaceProps {
  engagementId: string;
  streamType: string;
  loadedStreams: string[];
  streamDisplays?: StreamDisplayInfo[];
  industry?: string;
  functionUnits?: FunctionalUnit[];
  enterpriseFunctions?: EnterpriseFunction[];
  /** Show control to re-seed Actor–Method steps from stored BPMN. */
  showRefreshSteps?: boolean;
  /** Hide legacy link to /process-model (unified Process owns navigation). */
  hideProcessModelLink?: boolean;
  onParticipatingChange?: (breakdown: ParticipatingFunctionsBreakdown) => void;
}

export function ProcessWorkspace({
  engagementId,
  streamType,
  loadedStreams,
  streamDisplays,
  industry = "generic",
  functionUnits,
  enterpriseFunctions,
  showRefreshSteps = false,
  hideProcessModelLink = false,
  onParticipatingChange,
}: ProcessWorkspaceProps): React.ReactNode {
  void hideProcessModelLink;
  const { canEdit, canEditAll, canEditElement } = useRole();
  const { inventory, reloadInventory } = useInventory(engagementId);
  const editorRef = useRef<BpmnEditorHandle>(null);
  const [processState, setProcessState] = useState<ProcessState | null>(null);
  const [tasks, setTasks] = useState<
    Array<{
      id: string;
      name: string;
      functionUnit?: string;
      systems?: string[];
    }>
  >([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [selectedName, setSelectedName] = useState<string | null>(null);
  const [selectedType, setSelectedType] = useState<string | null>(null);
  const [filterFunction, setFilterFunction] = useState<string | "all">("all");
  const [suggestions, setSuggestions] = useState<AiGapSuggestion[]>([]);
  // The reply's `source`; null until an analysis returns (PB-133).
  const [gapSource, setGapSource] = useState<string | null>(null);
  const [analyzing, setAnalyzing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [draftingTags, setDraftingTags] = useState(false);
  const [draftingStructure, setDraftingStructure] = useState(false);
  const [structureProposals, setStructureProposals] = useState<
    BpmnEditProposal[]
  >([]);
  const [applyingStructureProposalKey, setApplyingStructureProposalKey] =
    useState<string | null>(null);
  const [saveMessage, setSaveMessage] = useState<string | null>(null);
  const [banner, setBanner] = useState<BannerState>(null);
  const [inspectorTab, setInspectorTab] = useState<InspectorTab>("tag");
  const [loading, setLoading] = useState(true);
  const [loadKind, setLoadKind] = useState<WorkspaceLoadKind>("ok");
  const [pendingReplaceSteps, setPendingReplaceSteps] = useState(false);
  const loadGeneration = useRef(0);
  // Plan S15 — F9. What the mounted editor already holds, so an external
  // change is imported and the editor's own output is not echoed back at it.
  const editorXmlRef = useRef<{ key: string; xml: string } | null>(null);
  // The `updatedAt` the API last returned: this client's precondition.
  const ackUpdatedAtRef = useRef<string | undefined>(undefined);
  // The editor's mount identity. It is deliberately the same expression the
  // `key` below uses: a change here is a remount, and a remount imports the
  // XML it is handed rather than needing one pushed.
  const editorKey = `${engagementId}-${streamType}-${canEditAll ? "edit" : "view"}`;

  const directory = useMemo(
    () => resolveEnterpriseFunctions(enterpriseFunctions, functionUnits),
    [enterpriseFunctions, functionUnits],
  );

  const publishParticipating = useCallback(
    (
      nextTasks: Array<{
        id: string;
        name: string;
        functionUnit?: string;
        systems?: string[];
      }>,
    ): void => {
      onParticipatingChange?.(
        deriveParticipatingFunctions(nextTasks, enterpriseFunctions, functionUnits),
      );
    },
    [enterpriseFunctions, functionUnits, onParticipatingChange],
  );

  const refreshTasks = useCallback(async (): Promise<void> => {
    const nextTasks = await processService.listTasks(engagementId, streamType);
    setTasks(nextTasks);
    publishParticipating(nextTasks);
  }, [engagementId, streamType, publishParticipating]);

  const runGapAnalysis = useCallback(async (): Promise<void> => {
    setAnalyzing(true);
    try {
      const result = await aiGapService.analyzeDebounced(
        engagementId,
        streamType,
      );
      setSuggestions(result.suggestions);
      setGapSource(result.source);
    } catch (error: unknown) {
      const message =
        error instanceof Error ? error.message : "Could not analyze gaps.";
      setSaveMessage(message);
      setBanner({ variant: "error", message });
    } finally {
      setAnalyzing(false);
    }
  }, [engagementId, streamType]);

  const load = useCallback(async (): Promise<void> => {
    const generation = loadGeneration.current + 1;
    loadGeneration.current = generation;
    setLoading(true);
    setSuggestions([]);
    setGapSource(null);
    await runWorkspaceLoad(async () => {
      const { primary, draftSettled } = await primaryBeforeDraft(
        () => processService.load(engagementId, streamType, industry),
        async () => {
          setAnalyzing(true);
          try {
            const next = await aiGapService.analyze(engagementId, streamType);
            if (generation !== loadGeneration.current) {
              return;
            }
            setSuggestions(next.suggestions);
            setGapSource(next.source);
          } finally {
            if (generation === loadGeneration.current) {
              setAnalyzing(false);
            }
          }
        },
      );
      setProcessState(primary);
      setStructureProposals([]);
      setSelectedId(null);
      setSelectedName(null);
      setSelectedType(null);
      await refreshTasks();
      void draftSettled.then((message) => {
        if (!message || generation !== loadGeneration.current) {
          return;
        }
        const text = `Gap analysis failed: ${message}`;
        setSaveMessage(text);
        setBanner({ variant: "error", message: text });
      });
    }, setLoadKind);
    setLoading(false);
  }, [engagementId, streamType, industry, refreshTasks]);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      void load();
    }, 0);
    return () => window.clearTimeout(timer);
  }, [load]);

  const selectedFunctionUnit = selectedId
    ? processState?.elementMeta[selectedId]?.functionUnit
    : undefined;
  const selectedApplications = selectedId
    ? (processState?.elementMeta[selectedId]?.systems ?? [])
    : [];
  const selectedAiSuggestion = selectedId
    ? processState?.elementMeta[selectedId]?.aiSuggestion
    : undefined;
  const suggestedApplications = stillOffered(
    inventory,
    selectedAiSuggestion?.systems ?? [],
  );

  const handleDraftTagsWithAi = async (): Promise<void> => {
    if (!canEdit) {
      return;
    }
    setDraftingTags(true);
    setSaveMessage(null);
    setBanner(null);
    try {
      const result = await agentService.draftProcessTags(
        engagementId,
        streamType,
      );
      const next = await processService.load(engagementId, streamType, industry);
      setProcessState(next);
      await refreshTasks();
      const message =
        result.suggestions.length > 0
          ? `AI proposed tags for ${result.suggestions.length} step(s) (source: ${result.source}) — review each suggestion.`
          : `No untagged steps to draft (source: ${result.source}).`;
      setSaveMessage(message);
      setBanner({
        variant: result.suggestions.length > 0 ? "info" : "success",
        message,
      });
      setInspectorTab("tag");
    } catch (error) {
      const message =
        error instanceof Error
          ? `Tag drafting failed: ${error.message}`
          : "Tag drafting failed.";
      setSaveMessage(message);
      setBanner({ variant: "error", message });
    }
    setDraftingTags(false);
  };

  const handleDraftStructureWithAi = async (): Promise<void> => {
    if (!canEditAll) {
      return;
    }

    setDraftingStructure(true);
    setSaveMessage(null);
    setBanner(null);
    try {
      const result = await agentService.draftBpmnEdits(engagementId, streamType);
      setStructureProposals(result.proposals);
      const message =
        result.proposals.length > 0
          ? `AI drafted ${result.proposals.length} BPMN structure proposal(s) (source: ${result.source}).`
          : `No BPMN structure proposals drafted (source: ${result.source}).`;
      setSaveMessage(message);
      setBanner({
        variant: result.proposals.length > 0 ? "info" : "success",
        message,
      });
      if (result.proposals.length > 0) {
        setInspectorTab("steps");
      }
    } catch (error) {
      const message =
        error instanceof Error
          ? `Structure drafting failed: ${error.message}`
          : "Structure drafting failed.";
      setSaveMessage(message);
      setBanner({ variant: "error", message });
    } finally {
      setDraftingStructure(false);
    }
  };

  const handleAcceptStructureProposal = async (
    proposal: BpmnEditProposal,
  ): Promise<void> => {
    if (!canEditAll) {
      return;
    }

    const proposalKey = getProposalKey(proposal);

    setApplyingStructureProposalKey(proposalKey);
    setSaveMessage(null);
    setBanner(null);
    try {
      await agentService.applyBpmnEdit(engagementId, streamType, proposal);
      const next = await processService.load(engagementId, streamType, industry);
      setProcessState(next);
      setStructureProposals((current) =>
        current.filter((item) => item !== proposal),
      );
      setSelectedId(null);
      setSelectedName(null);
      setSelectedType(null);
      await refreshTasks();
      await runGapAnalysis();
      notifyWizardProgressChanged();
      setSaveMessage("BPMN structure proposal applied.");
      setBanner({
        variant: "success",
        message: "BPMN structure proposal applied.",
      });
    } catch (error) {
      const message =
        error instanceof Error
          ? `Could not apply BPMN structure proposal: ${error.message}`
          : "Could not apply BPMN structure proposal.";
      setSaveMessage(message);
      setBanner({ variant: "error", message });
    } finally {
      setApplyingStructureProposalKey(null);
    }
  };

  const handleDismissStructureProposal = (
    proposal: BpmnEditProposal,
  ): void => {
    setStructureProposals((current) =>
      current.filter((item) => item !== proposal),
    );
    setSaveMessage("BPMN structure proposal dismissed.");
    setBanner({
      variant: "info",
      message: "BPMN structure proposal dismissed.",
    });
  };

  const selectedEditable = canEditElement(selectedFunctionUnit);

  const handleAcceptSuggestion = async (): Promise<void> => {
    if (!selectedId || !selectedEditable || !selectedAiSuggestion) {
      return;
    }
    try {
      setSaveMessage(null);
      const next = await processService.applySuggestion(
        engagementId,
        streamType,
        selectedId,
        { ...selectedAiSuggestion, systems: suggestedApplications },
      );
      await reloadInventory();
      setProcessState(next);
      await refreshTasks();
      await runGapAnalysis();
      notifyWizardProgressChanged();
    } catch (error: unknown) {
      const message =
        error instanceof Error ? error.message : "Could not save.";
      setSaveMessage(message);
      setBanner({ variant: "error", message });
    }
  };

  const handleDismissSuggestion = async (): Promise<void> => {
    if (!selectedId || !selectedEditable) {
      return;
    }
    try {
      setSaveMessage(null);
      const next = await processService.dismissSuggestion(
        engagementId,
        streamType,
        selectedId,
      );
      setProcessState(next);
    } catch (error: unknown) {
      const message =
        error instanceof Error ? error.message : "Could not save.";
      setSaveMessage(message);
      setBanner({ variant: "error", message });
    }
  };

  /** Resolves to why the step's applications were not changed, or null. */
  const handleTag = async (
    change: ApplicationTagChange,
  ): Promise<string | null> => {
    if (!selectedId || !selectedEditable) {
      return "Not saved: you cannot edit this step.";
    }

    try {
      setSaveMessage(null);
      const next = await processService.tagApplications(
        engagementId,
        streamType,
        selectedId,
        change,
      );
      // First, so a new application's name is there when its id is.
      await reloadInventory();
      setProcessState(next);
      await refreshTasks();
      notifyWizardProgressChanged();
      return null;
    } catch (error: unknown) {
      void reloadInventory();
      return tagFailure(error);
    }
  };

  const handleAssignFunction = async (
    functionUnit: string | undefined,
  ): Promise<void> => {
    if (!selectedId || !canEditElement(selectedFunctionUnit)) {
      return;
    }
    if (functionUnit !== undefined && !canEditElement(functionUnit)) {
      return;
    }

    try {
      setSaveMessage(null);
      const next = await processService.setFunctionUnit(
        engagementId,
        streamType,
        selectedId,
        functionUnit,
      );
      setProcessState(next);
      await refreshTasks();
      await runGapAnalysis();
      notifyWizardProgressChanged();
    } catch (error: unknown) {
      const message =
        error instanceof Error ? error.message : "Could not save.";
      setSaveMessage(message);
      setBanner({ variant: "error", message });
    }
  };

  // Plan S15 — F9, step 1. One write per settled edit, not one per bpmn-js
  // command. The pure half — the trailing window, the in-flight guard and the
  // rule for a restore that races a newer command — is
  // lib/process/xml-save-coalesce.ts.
  const writeXml = useCallback(
    async (xml: string): Promise<void> => {
      setSaveMessage(null);
      const next = await processService.saveXml(
        engagementId,
        streamType,
        xml,
        ackUpdatedAtRef.current,
      );
      ackUpdatedAtRef.current = next.updatedAt;
      setProcessState((current) =>
        current ? { ...current, updatedAt: next.updatedAt } : current,
      );
      notifyWizardProgressChanged();
      // The gap analysis is deliberately NOT awaited here. The in-flight
      // window exists to stop two WRITES racing; holding it open across a read
      // would wedge the queue, because aiGapService.analyzeDebounced
      // (lib/services/process-service.ts:175-199) clears a superseded timer
      // without settling the promise it already returned — so one concurrent
      // tag edit, which calls runGapAnalysis too, would leave this await
      // pending for ever and every later command queued behind it. The
      // never-settling promise is pre-existing and declared in the review
      // record; keeping it outside the guard is what makes it harmless here.
      void runGapAnalysis();
    },
    [engagementId, streamType, runGapAnalysis],
  );

  const reportXmlSaveFailure = useCallback(
    (error: unknown, restore: XmlRestore): void => {
      const stale = error instanceof BackendApiError && error.status === 409;

      // A refused stale write is the one failure where the LOCAL diagram is
      // the newer one. Putting the acknowledged XML back would discard the
      // consultant's work to undo a write the server never took, so the
      // diagram stays and the banner offers the reload instead.
      if (restore.kind === "restore" && !stale) {
        editorXmlRef.current = { key: editorKey, xml: restore.xml };
        setProcessState((current) =>
          current ? { ...current, bpmnXml: restore.xml } : current,
        );
        void editorRef.current?.importXml(restore.xml);
      }

      const message = stale
        ? error.message
        : error instanceof Error
          ? error.message
          : "Could not save process map.";
      setSaveMessage(message);
      setBanner(
        stale
          ? {
              variant: "error",
              message,
              actionLabel: "Reload the diagram",
              onAction: () => {
                // Clear the conflict before reloading, or the banner that sent
                // the consultant here is still on screen afterwards telling
                // them to do what they have just done (`ambiguous-signals`).
                setBanner(null);
                setSaveMessage(null);
                void load();
              },
            }
          : { variant: "error", message },
      );
    },
    [editorKey, load],
  );

  const writeXmlRef = useRef(writeXml);
  const reportXmlSaveFailureRef = useRef(reportXmlSaveFailure);

  useEffect(() => {
    writeXmlRef.current = writeXml;
    reportXmlSaveFailureRef.current = reportXmlSaveFailure;
  }, [writeXml, reportXmlSaveFailure]);

  // One coalescer per engagement and stream: a payload queued for one stream
  // must never be written to the next one. It is built in an effect, not in a
  // useMemo, because its two callbacks read refs and a ref must not be handed
  // to a function during render (react-hooks/refs).
  const xmlSavesRef = useRef<XmlSaveCoalescer | null>(null);

  useEffect(() => {
    const coalescer = createXmlSaveCoalescer({
      save: (xml: string) => writeXmlRef.current(xml),
      onFailed: (error: unknown, restore: XmlRestore) =>
        reportXmlSaveFailureRef.current(error, restore),
    });
    xmlSavesRef.current = coalescer;

    return () => {
      coalescer.cancel();
      if (xmlSavesRef.current === coalescer) {
        xmlSavesRef.current = null;
      }
    };
  }, [engagementId, streamType]);

  const handleXmlChange = (xml: string): void => {
    if (!canEditAll) {
      return;
    }

    // The editor produced this; it must not be imported back into the editor.
    editorXmlRef.current = { key: editorKey, xml };
    setStructureProposals([]);
    setProcessState((current) =>
      current ? { ...current, bpmnXml: xml } : current,
    );
    xmlSavesRef.current?.submit(xml);
  };

  const currentXml = processState?.bpmnXml;
  const currentUpdatedAt = processState?.updatedAt;

  useEffect(() => {
    ackUpdatedAtRef.current = currentUpdatedAt;
  }, [currentUpdatedAt]);

  // Plan S15 — F9, step 2. The editor imports once per mount, so every later
  // change the server makes — a reload, a rollback, an applied AI structure
  // proposal — is pushed through the handle instead of through a prop whose
  // effect cleanup is modeler.destroy().
  useEffect(() => {
    if (currentXml === undefined) {
      return;
    }

    const seen = editorXmlRef.current;
    if (seen === null || seen.key !== editorKey) {
      // The editor mounts, or remounts under this key, holding exactly this.
      editorXmlRef.current = { key: editorKey, xml: currentXml };
      return;
    }
    if (seen.xml === currentXml) {
      return;
    }

    editorXmlRef.current = { key: editorKey, xml: currentXml };
    void editorRef.current?.importXml(currentXml);
  }, [currentXml, editorKey]);

  const handleSave = async (): Promise<void> => {
    if (!processState || !canEditAll) {
      return;
    }

    const untagged = tasks.filter((task) => !task.functionUnit);
    if (untagged.length > 0) {
      const message = `${untagged.length} step(s) still missing function tags.`;
      setSaveMessage(message);
      setBanner({ variant: "warning", message });
      return;
    }

    setSaving(true);
    setSaveMessage(null);
    setBanner(null);
    try {
      await processService.saveXml(
        engagementId,
        streamType,
        processState.bpmnXml,
      );
      notifyWizardProgressChanged();
      setSaveMessage("Process map saved.");
      setBanner({ variant: "success", message: "Process map saved." });
    } catch (error: unknown) {
      const message =
        error instanceof Error ? error.message : "Could not save process map.";
      setSaveMessage(message);
      setBanner({ variant: "error", message });
    } finally {
      setSaving(false);
    }
  };

  const handleSelectTask = (taskId: string): void => {
    editorRef.current?.selectElement(taskId);
    setInspectorTab("tag");
  };

  // Only the confirm dialog calls this. It replaces the stream's steps from the
  // diagram's tasks: services/api/process_model_router.py's _seed_from_tasks
  // (:720) deletes every ProcessStepRow, then the MethodRows those steps used,
  // then those methods' MethodParamRows.
  const handleReplaceStepsFromDiagram = async (): Promise<void> => {
    setSaving(true);
    try {
      await processModelService.seedFromProcess(engagementId, streamType);
      notifyWizardProgressChanged();
      setSaveMessage("Steps replaced from diagram.");
      setBanner({
        variant: "success",
        message: "Steps replaced from diagram.",
      });
    } catch {
      setSaveMessage("Could not replace steps from diagram.");
      setBanner({
        variant: "error",
        message: "Could not replace steps from diagram.",
      });
    } finally {
      setSaving(false);
    }
  };

  if (loading || loadKind !== "ok" || !processState) {
    return (
      <WorkspaceLoadSwitch
        loading={loading}
        kind={workspaceKindForPayload(loadKind, processState != null)}
        onRetry={() => void load()}
        loadingMessage="Loading process workspace…"
      />
    );
  }

  const busy =
    saving ||
    draftingTags ||
    draftingStructure ||
    applyingStructureProposalKey !== null;

  return (
    <div className="mx-auto flex max-w-[1600px] flex-col gap-4">
      <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <StreamTabs
          engagementId={engagementId}
          loadedStreams={loadedStreams}
          activeStream={streamType}
          streamDisplays={streamDisplays}
        />
        <div className="flex flex-wrap gap-2">
          {canEditAll ? (
            <>
              {showRefreshSteps ? (
                <Button
                  size="sm"
                  variant="outline"
                  className="gap-2"
                  disabled={busy}
                  onClick={() => setPendingReplaceSteps(true)}
                >
                  Replace steps from diagram
                </Button>
              ) : null}
              <Button
                size="sm"
                variant="outline"
                className="gap-2"
                disabled={busy}
                onClick={() => void handleDraftTagsWithAi()}
              >
                {draftingTags ? (
                  <Loader2 className="size-4 animate-spin" />
                ) : (
                  <Sparkles className="size-4" />
                )}
                Draft tags with AI
              </Button>
              <Button
                size="sm"
                variant="outline"
                className="gap-2"
                disabled={busy}
                onClick={() => void handleDraftStructureWithAi()}
              >
                {draftingStructure ? (
                  <Loader2 className="size-4 animate-spin" />
                ) : (
                  <Sparkles className="size-4" />
                )}
                Draft structure with AI
              </Button>
              <Button
                size="sm"
                className="gap-2"
                disabled={busy}
                onClick={() => void handleSave()}
              >
                <Save className="size-4" />
                Save process
              </Button>
            </>
          ) : null}
        </div>
      </div>

      {banner || saveMessage ? (
        <StatusBanner
          variant={banner?.variant ?? "info"}
          message={banner?.message ?? saveMessage ?? ""}
          actionLabel={banner?.actionLabel}
          onAction={banner?.onAction}
          onDismiss={() => {
            setBanner(null);
            setSaveMessage(null);
          }}
        />
      ) : null}

      <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_340px]">
        <div className="space-y-4">
          <div className="h-[520px]">
            <BpmnEditor
              ref={editorRef}
              key={editorKey}
              xml={processState.bpmnXml}
              readOnly={!canEditAll}
              onSelectionChange={(selection) => {
                setSelectedId(selection?.id ?? null);
                setSelectedName(selection?.name ?? null);
                setSelectedType(selection?.type ?? null);
                if (selection) {
                  setInspectorTab("tag");
                }
              }}
              onXmlChange={handleXmlChange}
            />
          </div>

          <GapSuggestionsDrawer
            suggestions={suggestions}
            loading={analyzing}
            modelSource={gapSource}
            onSelectElement={handleSelectTask}
            collapsible
          />

          <SystemCoverageMatrix
            tasks={tasks}
            inventory={inventory}
            enterpriseFunctions={enterpriseFunctions}
            onSelectTask={handleSelectTask}
          />
        </div>

        <div className="flex flex-col gap-3">
          <div
            role="tablist"
            aria-label="Current Flow inspector"
            className="inline-flex overflow-hidden rounded-md border border-border"
          >
            {(
              [
                { id: "tag", label: "Tag step" },
                {
                  id: "steps",
                  label:
                    structureProposals.length > 0
                      ? `Steps (${structureProposals.length})`
                      : "Steps",
                },
                { id: "notes", label: "Notes" },
              ] as const
            ).map((tab) => (
              <button
                key={tab.id}
                type="button"
                role="tab"
                aria-selected={inspectorTab === tab.id}
                className={cn(
                  "flex-1 px-3 py-2 text-sm transition-colors",
                  inspectorTab === tab.id
                    ? "bg-accent text-accent-foreground"
                    : "text-muted-foreground hover:bg-muted/40",
                )}
                onClick={() => setInspectorTab(tab.id)}
              >
                {tab.label}
              </button>
            ))}
          </div>

          {inspectorTab === "tag" ? (
            <div className="flex flex-col gap-4" role="tabpanel">
              <FunctionTagPanel
                elementId={selectedId}
                elementName={selectedName}
                elementType={selectedType}
                functionUnit={selectedFunctionUnit}
                enterpriseFunctions={directory}
                aiSuggestion={selectedAiSuggestion}
                suggestedApplications={suggestedApplications.map((id) =>
                  applicationName(inventory, id),
                )}
                canEdit={selectedEditable}
                onAssign={(unit) => void handleAssignFunction(unit)}
                onAcceptSuggestion={() => void handleAcceptSuggestion()}
                onDismissSuggestion={() => void handleDismissSuggestion()}
              />

              {selectedId && selectedType?.includes("Task") ? (
                <ApplicationTagPanel
                  key={selectedId}
                  inventory={inventory}
                  applicationIds={selectedApplications}
                  canEdit={selectedEditable}
                  onTag={handleTag}
                  onRetry={() => void reloadInventory()}
                />
              ) : null}
            </div>
          ) : null}

          {inspectorTab === "steps" ? (
            <div className="flex flex-col gap-4" role="tabpanel">
              <BpmnEditProposalsPanel
                proposals={structureProposals}
                canEdit={canEditAll}
                drafting={draftingStructure}
                applyingProposalKey={applyingStructureProposalKey}
                onAccept={(proposal) =>
                  void handleAcceptStructureProposal(proposal)
                }
                onDismiss={handleDismissStructureProposal}
              />

              <div className="space-y-2 rounded-lg border border-border bg-card p-4">
                <div className="flex items-center gap-2">
                  <Filter className="size-4 text-muted-foreground" />
                  <Label htmlFor="task-filter">Filter steps</Label>
                </div>
                <Select
                  value={filterFunction}
                  onValueChange={(value) =>
                    setFilterFunction(
                      !value || value === "all" ? "all" : value,
                    )
                  }
                >
                  <SelectTrigger id="task-filter">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="all">All functions</SelectItem>
                    {directory.map((unit) => (
                      <SelectItem key={unit.id} value={unit.id}>
                        {unit.label}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
                <BpmnTaskList
                  tasks={tasks}
                  selectedId={selectedId}
                  filterFunction={filterFunction}
                  enterpriseFunctions={directory}
                  onSelect={handleSelectTask}
                />
              </div>
            </div>
          ) : null}

          {inspectorTab === "notes" ? (
            <div className="min-h-[280px]" role="tabpanel">
              <CommentThread
                engagementId={engagementId}
                streamType={streamType}
                targetId={selectedId}
                targetLabel={selectedName}
                targetFunctionUnit={selectedFunctionUnit}
              />
            </div>
          ) : null}
        </div>
      </div>

      <Dialog
        open={pendingReplaceSteps}
        onOpenChange={(open) => {
          if (!open) {
            setPendingReplaceSteps(false);
          }
        }}
      >
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Replace steps from diagram?</DialogTitle>
            <DialogDescription>
              This replaces every step, method and parameter for this process
              from the diagram&apos;s tasks. Actor, method and data-flow capture
              for this stream is deleted and cannot be undone.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button
              type="button"
              variant="outline"
              onClick={() => setPendingReplaceSteps(false)}
            >
              Cancel
            </Button>
            <Button
              type="button"
              variant="destructive"
              disabled={busy}
              onClick={() => {
                setPendingReplaceSteps(false);
                void handleReplaceStepsFromDiagram();
              }}
            >
              Replace steps
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
