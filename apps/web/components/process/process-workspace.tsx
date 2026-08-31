"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { Filter, Loader2, Save, Sparkles } from "lucide-react";
import dynamic from "next/dynamic";
import Link from "next/link";
import type { BpmnEditorHandle } from "@/components/bpmn/bpmn-editor";
import { BpmnEditProposalsPanel, getProposalKey } from "@/components/process/bpmn-edit-proposals-panel";
import { FunctionTagPanel } from "@/components/bpmn/function-tag-panel";
import { SystemTagPanel } from "@/components/bpmn/system-tag-panel";
import { BpmnTaskList } from "@/components/bpmn/bpmn-task-list";
import { CommentThread } from "@/components/comments/comment-thread";
import { GapSuggestionsDrawer } from "@/components/ai/gap-suggestions-drawer";
import { SystemCoverageMatrix } from "@/components/process/system-coverage-matrix";
import { FunctionUnitLegend } from "@/components/functions/function-unit-legend";
import { StreamTabs } from "@/components/streams/stream-tabs";
import { ObjectivesContextPanel } from "@/components/teleology/objectives-context-panel";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { FUNCTION_UNITS } from "@/lib/constants/function-units";
import { VALUE_STREAM_META } from "@/lib/constants/value-streams";
import { useRole } from "@/lib/context/role-context";
import type { BpmnEditProposal } from "@/lib/api/agent-service";
import { agentService } from "@/lib/api/agent-service";
import { processModelService } from "@/lib/api/process-model-service";
import {
  aiGapService,
  processService,
} from "@/lib/services/process-service";
import { teleologyService } from "@/lib/services/teleology-service";
import {
  runWorkspaceLoad,
  workspaceKindForPayload,
  type WorkspaceLoadKind,
} from "@/lib/api/workspace-load";
import { WorkspaceLoadSwitch } from "@/components/engagements/workspace-load-switch";
import type {
  AiGapSuggestion,
  FunctionalUnit,
  ProcessState,
  TeleologyRow,
  ValueStreamType,
} from "@/lib/types";
import { cn } from "@/lib/utils";
import { buttonVariants } from "@/components/ui/button";

function isFunctionalUnit(value: string | null): value is FunctionalUnit {
  return value !== null && FUNCTION_UNITS.some((unit) => unit.id === value);
}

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

interface ProcessWorkspaceProps {
  engagementId: string;
  streamType: ValueStreamType;
  loadedStreams: ValueStreamType[];
  industry?: string;
  functionUnits?: FunctionalUnit[];
  /** Show control to re-seed Actor–Method steps from stored BPMN. */
  showRefreshSteps?: boolean;
  /** Hide legacy link to /process-model (unified Process owns navigation). */
  hideProcessModelLink?: boolean;
}

export function ProcessWorkspace({
  engagementId,
  streamType,
  loadedStreams,
  industry = "generic",
  functionUnits,
  showRefreshSteps = false,
  hideProcessModelLink = false,
}: ProcessWorkspaceProps): React.ReactNode {
  const { canEdit, canEditAll, canEditElement } = useRole();
  const editorRef = useRef<BpmnEditorHandle>(null);
  const [processState, setProcessState] = useState<ProcessState | null>(null);
  const [tasks, setTasks] = useState<
    Array<{
      id: string;
      name: string;
      functionUnit?: FunctionalUnit;
      systems?: string[];
    }>
  >([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [selectedName, setSelectedName] = useState<string | null>(null);
  const [selectedType, setSelectedType] = useState<string | null>(null);
  const [filterFunction, setFilterFunction] = useState<FunctionalUnit | "all">(
    "all",
  );
  const [suggestions, setSuggestions] = useState<AiGapSuggestion[]>([]);
  const [analyzing, setAnalyzing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [draftingTags, setDraftingTags] = useState(false);
  const [draftingStructure, setDraftingStructure] = useState(false);
  const [structureProposals, setStructureProposals] = useState<BpmnEditProposal[]>(
    [],
  );
  const [applyingStructureProposalKey, setApplyingStructureProposalKey] =
    useState<string | null>(null);
  const [saveMessage, setSaveMessage] = useState<string | null>(null);
  const [teleologyRows, setTeleologyRows] = useState<TeleologyRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadKind, setLoadKind] = useState<WorkspaceLoadKind>("ok");

  const refreshTasks = useCallback(async (): Promise<void> => {
    const nextTasks = await processService.listTasks(engagementId, streamType);
    setTasks(nextTasks);
  }, [engagementId, streamType]);

  const runGapAnalysis = useCallback(async (): Promise<void> => {
    setAnalyzing(true);
    try {
      const result = await aiGapService.analyzeDebounced(
        engagementId,
        streamType,
      );
      setSuggestions(result);
    } catch (error: unknown) {
      setSaveMessage(
        error instanceof Error ? error.message : "Could not analyze gaps.",
      );
    } finally {
      setAnalyzing(false);
    }
  }, [engagementId, streamType]);

  const load = useCallback(async (): Promise<void> => {
    setLoading(true);
    await runWorkspaceLoad(async () => {
      const state = await processService.load(
        engagementId,
        streamType,
        industry,
      );
      const matrix = await teleologyService.getMatrix(engagementId);
      const suggestions = await aiGapService.analyze(engagementId, streamType);
      setProcessState(state);
      setStructureProposals([]);
      setSelectedId(null);
      setSelectedName(null);
      setSelectedType(null);
      setTeleologyRows(
        matrix
          ? matrix.rows.filter((row) => row.streamType === streamType)
          : [],
      );
      setSuggestions(suggestions);
      await refreshTasks();
    }, setLoadKind);
    setLoading(false);
  }, [engagementId, streamType, industry, refreshTasks]);

  useEffect(() => {
    void load();
  }, [load]);

  const selectedFunctionUnit = selectedId
    ? processState?.elementMeta[selectedId]?.functionUnit
    : undefined;
  const selectedSystems = selectedId
    ? (processState?.elementMeta[selectedId]?.systems ?? [])
    : [];
  const selectedAiSuggestion = selectedId
    ? processState?.elementMeta[selectedId]?.aiSuggestion
    : undefined;

  const handleDraftTagsWithAi = async (): Promise<void> => {
    if (!canEdit) {
      return;
    }
    setDraftingTags(true);
    setSaveMessage(null);
    try {
      const result = await agentService.draftProcessTags(engagementId, streamType);
      const next = await processService.load(engagementId, streamType, industry);
      setProcessState(next);
      await refreshTasks();
      setSaveMessage(
        result.suggestions.length > 0
          ? `AI proposed tags for ${result.suggestions.length} step(s) (source: ${result.source}) — review each suggestion.`
          : `No untagged steps to draft (source: ${result.source}).`,
      );
    } catch (error) {
      setSaveMessage(
        error instanceof Error
          ? `Tag drafting failed: ${error.message}`
          : "Tag drafting failed.",
      );
    }
    setDraftingTags(false);
  };

  const handleDraftStructureWithAi = async (): Promise<void> => {
    if (!canEditAll) {
      return;
    }

    setDraftingStructure(true);
    setSaveMessage(null);
    try {
      const result = await agentService.draftBpmnEdits(engagementId, streamType);
      setStructureProposals(result.proposals);
      setSaveMessage(
        result.proposals.length > 0
          ? `AI drafted ${result.proposals.length} BPMN structure proposal(s) (source: ${result.source}).`
          : `No BPMN structure proposals drafted (source: ${result.source}).`,
      );
    } catch (error) {
      setSaveMessage(
        error instanceof Error
          ? `Structure drafting failed: ${error.message}`
          : "Structure drafting failed.",
      );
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
    try {
      await agentService.applyBpmnEdit(engagementId, streamType, proposal);
      const next = await processService.load(engagementId, streamType, industry);
      setProcessState(next);
      setStructureProposals((current) => current.filter((item) => item !== proposal));
      setSelectedId(null);
      setSelectedName(null);
      setSelectedType(null);
      await refreshTasks();
      await runGapAnalysis();
      setSaveMessage("BPMN structure proposal applied.");
    } catch (error) {
      setSaveMessage(
        error instanceof Error
          ? `Could not apply BPMN structure proposal: ${error.message}`
          : "Could not apply BPMN structure proposal.",
      );
    } finally {
      setApplyingStructureProposalKey(null);
    }
  };

  const handleDismissStructureProposal = (
    proposal: BpmnEditProposal,
  ): void => {
    setStructureProposals((current) => current.filter((item) => item !== proposal));
    setSaveMessage("BPMN structure proposal dismissed.");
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
        selectedAiSuggestion,
      );
      setProcessState(next);
      await refreshTasks();
      await runGapAnalysis();
    } catch (error: unknown) {
      setSaveMessage(
        error instanceof Error ? error.message : "Could not save.",
      );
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
      setSaveMessage(
        error instanceof Error ? error.message : "Could not save.",
      );
    }
  };

  const handleSetSystems = async (systems: string[]): Promise<void> => {
    if (!selectedId || !selectedEditable) {
      return;
    }

    try {
      setSaveMessage(null);
      const next = await processService.setSystems(
        engagementId,
        streamType,
        selectedId,
        systems,
      );
      setProcessState(next);
      await refreshTasks();
    } catch (error: unknown) {
      setSaveMessage(
        error instanceof Error ? error.message : "Could not save.",
      );
    }
  };

  const handleAssignFunction = async (
    functionUnit: FunctionalUnit | undefined,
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
    } catch (error: unknown) {
      setSaveMessage(
        error instanceof Error ? error.message : "Could not save.",
      );
    }
  };

  const handleXmlChange = async (xml: string): Promise<void> => {
    if (!canEditAll) {
      return;
    }

    const previousXml = processState?.bpmnXml;
    setStructureProposals([]);
    setProcessState((current) =>
      current ? { ...current, bpmnXml: xml } : current,
    );
    try {
      setSaveMessage(null);
      await processService.saveXml(engagementId, streamType, xml);
      await runGapAnalysis();
    } catch (error: unknown) {
      if (previousXml !== undefined) {
        setProcessState((current) =>
          current ? { ...current, bpmnXml: previousXml } : current,
        );
      }
      setSaveMessage(
        error instanceof Error ? error.message : "Could not save process map.",
      );
    }
  };

  const handleSave = async (): Promise<void> => {
    if (!processState || !canEditAll) {
      return;
    }

    const untagged = tasks.filter((task) => !task.functionUnit);
    if (untagged.length > 0) {
      setSaveMessage(`${untagged.length} step(s) still missing function tags.`);
      return;
    }

    setSaving(true);
    setSaveMessage(null);
    try {
      await processService.saveXml(
        engagementId,
        streamType,
        processState.bpmnXml,
      );
      setSaveMessage("Process map saved.");
    } catch (error: unknown) {
      setSaveMessage(
        error instanceof Error ? error.message : "Could not save process map.",
      );
    } finally {
      setSaving(false);
    }
  };

  const handleSelectTask = (taskId: string): void => {
    editorRef.current?.selectElement(taskId);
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

  const meta = VALUE_STREAM_META[streamType];

  return (
    <div className="mx-auto flex max-w-[1600px] flex-col gap-4">
      <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <StreamTabs
          engagementId={engagementId}
          loadedStreams={loadedStreams}
          activeStream={streamType}
        />
        <div className="flex gap-2">
          {canEditAll ? (
            <>
              {showRefreshSteps ? (
                <Button
                  size="sm"
                  variant="outline"
                  className="gap-2"
                  disabled={
                    saving ||
                    draftingTags ||
                    draftingStructure ||
                    applyingStructureProposalKey !== null
                  }
                  onClick={() => {
                    void (async () => {
                      setSaving(true);
                      try {
                        await processModelService.seedFromProcess(
                          engagementId,
                          streamType,
                        );
                        setSaveMessage("Steps refreshed from diagram.");
                      } catch {
                        setSaveMessage("Could not refresh steps from diagram.");
                      } finally {
                        setSaving(false);
                      }
                    })();
                  }}
                >
                  Refresh steps from diagram
                </Button>
              ) : null}
              <Button
                size="sm"
                variant="outline"
                className="gap-2"
                disabled={
                  draftingTags ||
                  draftingStructure ||
                  saving ||
                  applyingStructureProposalKey !== null
                }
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
                disabled={
                  draftingTags ||
                  draftingStructure ||
                  saving ||
                  applyingStructureProposalKey !== null
                }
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
                disabled={
                  saving ||
                  draftingTags ||
                  draftingStructure ||
                  applyingStructureProposalKey !== null
                }
                onClick={() => void handleSave()}
              >
                <Save className="size-4" />
                Save process
              </Button>
            </>
          ) : null}
          {!hideProcessModelLink ? (
            <Link
              href={`/engagements/${engagementId}/streams/${streamType}/process-model`}
              className={cn(buttonVariants({ variant: "outline", size: "sm" }))}
            >
              Process model (steps)
            </Link>
          ) : null}
          <Link
            href={`/engagements/${engagementId}/streams/${streamType}/ontology`}
            className={cn(buttonVariants({ variant: "outline", size: "sm" }))}
          >
            Ontology
          </Link>
        </div>
      </div>

      {saveMessage ? (
        <p className="text-sm text-muted-foreground">{saveMessage}</p>
      ) : null}

      <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_340px]">
        <div className="space-y-4">
          <div className="rounded-lg border border-border bg-card p-3">
            <p className="text-sm font-medium">
              {meta.shortLabel} · {meta.label}
            </p>
            <p className="text-xs text-muted-foreground">
              Customize the BPMN map. Tag every task with an enterprise function
              unit.
            </p>
          </div>

          <div className="h-[520px]">
            <BpmnEditor
              ref={editorRef}
              key={`${engagementId}-${streamType}-${canEditAll ? "edit" : "view"}`}
              xml={processState.bpmnXml}
              readOnly={!canEditAll}
              onSelectionChange={(selection) => {
                setSelectedId(selection?.id ?? null);
                setSelectedName(selection?.name ?? null);
                setSelectedType(selection?.type ?? null);
              }}
              onXmlChange={(xml) => void handleXmlChange(xml)}
            />
          </div>

          <GapSuggestionsDrawer
            suggestions={suggestions}
            loading={analyzing}
            onSelectElement={handleSelectTask}
          />

          <SystemCoverageMatrix tasks={tasks} onSelectTask={handleSelectTask} />
        </div>

        <div className="flex flex-col gap-4">
          <BpmnEditProposalsPanel
            proposals={structureProposals}
            canEdit={canEditAll}
            drafting={draftingStructure}
            applyingProposalKey={applyingStructureProposalKey}
            onAccept={(proposal) => void handleAcceptStructureProposal(proposal)}
            onDismiss={handleDismissStructureProposal}
          />

          <FunctionTagPanel
            elementId={selectedId}
            elementName={selectedName}
            elementType={selectedType}
            functionUnit={selectedFunctionUnit}
            availableUnits={functionUnits}
            aiSuggestion={selectedAiSuggestion}
            canEdit={selectedEditable}
            onAssign={(unit) => void handleAssignFunction(unit)}
            onAcceptSuggestion={() => void handleAcceptSuggestion()}
            onDismissSuggestion={() => void handleDismissSuggestion()}
          />

          <SystemTagPanel
            elementId={selectedId}
            elementType={selectedType}
            systems={selectedSystems}
            canEdit={selectedEditable}
            onChange={(systems) => void handleSetSystems(systems)}
          />

          <ObjectivesContextPanel
            engagementId={engagementId}
            streamType={streamType}
            functionUnit={selectedFunctionUnit}
            rows={teleologyRows}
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
                  value === "all" ? "all" : isFunctionalUnit(value) ? value : "all",
                )
              }
            >
              <SelectTrigger id="task-filter">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">All functions</SelectItem>
                {FUNCTION_UNITS.map((unit) => (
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
              onSelect={handleSelectTask}
            />
          </div>

          <div className="min-h-[280px]">
            <CommentThread
              engagementId={engagementId}
              streamType={streamType}
              targetId={selectedId}
              targetLabel={selectedName}
              targetFunctionUnit={selectedFunctionUnit}
            />
          </div>

          <FunctionUnitLegend compact units={functionUnits} />
        </div>
      </div>
    </div>
  );
}
