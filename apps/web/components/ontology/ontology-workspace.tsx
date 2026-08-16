"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  AlertCircle,
  ArrowRight,
  CheckCircle2,
  Loader2,
  RefreshCw,
} from "lucide-react";
import {
  OntologyApiError,
  ontologyService,
} from "@/lib/api/ontology-service";
import {
  agentService,
  type ConceptProposal,
  type LinkProposal,
} from "@/lib/api/agent-service";
import { agentTriggerService } from "@/lib/api/agent-trigger-service";
import { AgentTriggerBanner } from "@/components/ai/agent-trigger-banner";
import { processService } from "@/lib/services/process-service";
import { teleologyService } from "@/lib/services/teleology-service";
import { StreamTabs } from "@/components/streams/stream-tabs";
import { OwlGraphViewer } from "@/components/ontology/owl-graph-viewer";
import { OwlClassTree } from "@/components/ontology/owl-class-tree";
import { OwlClassPanel } from "@/components/ontology/owl-class-panel";
import { ShaclViolationsPanel } from "@/components/ontology/shacl-violations-panel";
import { BpmnLinkPanel } from "@/components/ontology/bpmn-link-panel";
import { GoalLinkPanel } from "@/components/ontology/goal-link-panel";
import { ObjectivesContextPanel } from "@/components/teleology/objectives-context-panel";
import { ThesaurusPanel } from "@/components/ontology/thesaurus-panel";
import { AiLinkSuggestionsPanel } from "@/components/ontology/ai-link-suggestions-panel";
import { FunctionUnitLegend } from "@/components/functions/function-unit-legend";
import { Button, buttonVariants } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { useRole } from "@/lib/context/role-context";
import type {
  FunctionalUnit,
  Industry,
  OntologyGraph,
  OwlClass,
  ShaclViolation,
  TeleologyRow,
  ValueStreamType,
} from "@/lib/types";

interface OntologyWorkspaceProps {
  engagementId: string;
  streamType: ValueStreamType;
  loadedStreams: ValueStreamType[];
  industry?: Industry;
}

export function OntologyWorkspace({
  engagementId,
  streamType,
  loadedStreams,
  industry = "generic",
}: OntologyWorkspaceProps): React.ReactNode {
  const { canEdit, canEditAll, canEditElement } = useRole();
  const [graph, setGraph] = useState<OntologyGraph | null>(null);
  const [tasks, setTasks] = useState<
    Array<{ id: string; name: string; functionUnit?: FunctionalUnit }>
  >([]);
  const [teleologyRows, setTeleologyRows] = useState<TeleologyRow[]>([]);
  const [selectedClass, setSelectedClass] = useState<OwlClass | null>(null);
  const [selectedTaskId, setSelectedTaskId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [apiOnline, setApiOnline] = useState(true);
  const [savingClass, setSavingClass] = useState(false);
  const [validatingStream, setValidatingStream] = useState(false);
  const [linking, setLinking] = useState(false);
  const [draftingLinks, setDraftingLinks] = useState(false);
  const [bpmnLinkSuggestions, setBpmnLinkSuggestions] = useState<LinkProposal[]>(
    [],
  );
  const [conceptMappingSuggestions, setConceptMappingSuggestions] = useState<
    ConceptProposal[]
  >([]);
  const [violations, setViolations] = useState<ShaclViolation[]>([]);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [statusTone, setStatusTone] = useState<"muted" | "success" | "warning">(
    "muted",
  );
  const [triggerBanner, setTriggerBanner] = useState<string | null>(null);
  const autoLinksTriggered = useRef(false);

  const showNeutralStatus = (message: string | null): void => {
    setStatusTone("muted");
    setStatusMessage(message);
  };

  const showSuccessStatus = (message: string): void => {
    setStatusTone("success");
    setStatusMessage(message);
  };

  const showWarningStatus = (message: string): void => {
    setStatusTone("warning");
    setStatusMessage(message);
  };

  const loadData = useCallback(async (): Promise<void> => {
    setLoading(true);
    setError(null);

    try {
      const health = await ontologyService.health();
      setApiOnline(health.fuseki);

      // Baseline graph init is consultant-only; stakeholders read the existing graph.
      if (canEditAll) {
        await ontologyService.initialize(engagementId, streamType, industry);
      }
      const [graphData, taskData, teleologyData] = await Promise.all([
        ontologyService.getGraph(engagementId, streamType),
        processService.listTasks(engagementId, streamType),
        teleologyService.getMatrix(engagementId).catch(() => null),
      ]);

      setGraph(graphData);
      setTasks(taskData);
      setTeleologyRows(
        teleologyData
          ? teleologyData.rows.filter((row) => row.streamType === streamType)
          : [],
      );
      setSelectedClass((current) => {
        if (!current) {
          return graphData.classes[0] ?? null;
        }
        return (
          graphData.classes.find((item) => item.uri === current.uri) ??
          graphData.classes[0] ??
          null
        );
      });

      if (canEditAll && !autoLinksTriggered.current) {
        autoLinksTriggered.current = true;
        const trigger = await agentTriggerService.onOntologyGraphReady(
          engagementId,
          streamType,
          graphData.classes.length,
        );
        if (trigger) {
          setBpmnLinkSuggestions(trigger.bpmnLinks);
          setConceptMappingSuggestions(trigger.conceptMappings);
          setTriggerBanner(trigger.message);
        }
      }
    } catch (err) {
      setApiOnline(false);
      setError(
        err instanceof OntologyApiError
          ? err.message
          : "Ontology API unavailable. Run docker compose up fuseki api.",
      );
    } finally {
      setLoading(false);
    }
  }, [engagementId, streamType, industry, canEditAll]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const refreshGraph = async (): Promise<void> => {
    const graphData = await ontologyService.getGraph(engagementId, streamType);
    setGraph(graphData);
    setSelectedClass((current) => {
      if (!current) {
        return graphData.classes[0] ?? null;
      }
      return (
        graphData.classes.find((item) => item.uri === current.uri) ??
        graphData.classes[0] ??
        null
      );
    });
  };

  const selectedClassEditable = canEditElement(selectedClass?.functionUnit);

  const handleDraftLinksWithAi = async (): Promise<void> => {
    if (!canEditAll) {
      return;
    }
    setDraftingLinks(true);
    showNeutralStatus(null);
    try {
      const result = await agentService.draftOntologyLinks(
        engagementId,
        streamType,
      );
      setBpmnLinkSuggestions(result.bpmnLinks);
      setConceptMappingSuggestions(result.conceptMappings);
      showNeutralStatus(
        `AI proposed ${result.bpmnLinks.length} step link(s) and ${result.conceptMappings.length} concept mapping(s) (source: ${result.source}).`,
      );
    } catch (error) {
      showWarningStatus(
        error instanceof Error
          ? `Link drafting failed: ${error.message}`
          : "Link drafting failed.",
      );
    }
    setDraftingLinks(false);
  };

  const handleApplyBpmnLink = async (proposal: LinkProposal): Promise<void> => {
    const unit = graph?.classes.find((c) => c.uri === proposal.classUri)?.functionUnit;
    if (!canEditElement(unit)) {
      return;
    }
    setLinking(true);
    try {
      await ontologyService.linkBpmnElement(
        engagementId,
        streamType,
        proposal.classUri,
        proposal.taskId,
      );
      await refreshGraph();
      setBpmnLinkSuggestions((current) =>
        current.filter(
          (item) =>
            !(
              item.classUri === proposal.classUri &&
              item.taskId === proposal.taskId
            ),
        ),
      );
      setSelectedTaskId(proposal.taskId);
      showNeutralStatus(
        `Linked ${proposal.taskName} to ${proposal.classLabel}.`,
      );
    } catch (err) {
      setError(
        err instanceof OntologyApiError ? err.message : "Link apply failed.",
      );
    } finally {
      setLinking(false);
    }
  };

  const handleApplyConceptMapping = async (
    proposal: ConceptProposal,
  ): Promise<void> => {
    const unit = graph?.classes.find((c) => c.uri === proposal.classUri)?.functionUnit;
    if (!canEditElement(unit)) {
      return;
    }
    setLinking(true);
    try {
      await ontologyService.mapConcept(
        engagementId,
        streamType,
        proposal.classUri,
        proposal.conceptUri,
      );
      await refreshGraph();
      setConceptMappingSuggestions((current) =>
        current.filter(
          (item) =>
            !(
              item.classUri === proposal.classUri &&
              item.conceptUri === proposal.conceptUri
            ),
        ),
      );
      showNeutralStatus(
        `Mapped ${proposal.classLabel} to ${proposal.conceptLabel}.`,
      );
    } catch (err) {
      setError(
        err instanceof OntologyApiError ? err.message : "Concept apply failed.",
      );
    } finally {
      setLinking(false);
    }
  };

  const applyClassUpdate = (updated: OwlClass): void => {
    setGraph((current) =>
      current
        ? {
            ...current,
            classes: current.classes.map((item) =>
              item.uri === updated.uri ? updated : item,
            ),
          }
        : current,
    );
    setSelectedClass(updated);
  };

  const handleMapConcept = async (conceptUri: string): Promise<void> => {
    if (!selectedClass || !selectedClassEditable) {
      return;
    }
    setLinking(true);
    try {
      const updated = await ontologyService.mapConcept(
        engagementId,
        streamType,
        selectedClass.uri,
        conceptUri,
      );
      applyClassUpdate(updated);
      showNeutralStatus(`Mapped ${updated.label} to thesaurus concept.`);
    } catch (err) {
      setError(
        err instanceof OntologyApiError ? err.message : "Concept map failed.",
      );
    } finally {
      setLinking(false);
    }
  };

  const handleUnmapConcept = async (conceptUri: string): Promise<void> => {
    if (!selectedClass || !selectedClassEditable) {
      return;
    }
    setLinking(true);
    try {
      const updated = await ontologyService.unmapConcept(
        engagementId,
        streamType,
        selectedClass.uri,
        conceptUri,
      );
      applyClassUpdate(updated);
      showNeutralStatus("Concept mapping removed.");
    } catch (err) {
      setError(
        err instanceof OntologyApiError ? err.message : "Unmap failed.",
      );
    } finally {
      setLinking(false);
    }
  };

  const handlePromoteSeed = async (conceptUri: string): Promise<void> => {
    if (!selectedClass || !canEditAll) {
      return;
    }
    setLinking(true);
    try {
      const updated = await ontologyService.promoteSeed(
        engagementId,
        streamType,
        selectedClass.uri,
        conceptUri,
      );
      applyClassUpdate(updated);
      showNeutralStatus(`Promoted seed for ${updated.label}.`);
    } catch (err) {
      setError(
        err instanceof OntologyApiError ? err.message : "Promote failed.",
      );
    } finally {
      setLinking(false);
    }
  };

  const handleDemoteSeed = async (conceptUri: string): Promise<void> => {
    if (!selectedClass || !canEditAll) {
      return;
    }
    setLinking(true);
    try {
      const updated = await ontologyService.demoteSeed(
        engagementId,
        streamType,
        selectedClass.uri,
        conceptUri,
      );
      applyClassUpdate(updated);
      showNeutralStatus(`Demoted seed for ${updated.label}.`);
    } catch (err) {
      setError(
        err instanceof OntologyApiError ? err.message : "Demote failed.",
      );
    } finally {
      setLinking(false);
    }
  };

  const handleSaveClass = async (updates: {
    label: string;
    functionUnit?: FunctionalUnit;
  }): Promise<void> => {
    if (!selectedClass || !selectedClassEditable) {
      return;
    }

    setSavingClass(true);
    showNeutralStatus(null);
    try {
      const updated = await ontologyService.updateClass(
        engagementId,
        streamType,
        selectedClass.uri,
        updates,
      );
      applyClassUpdate(updated);
      setViolations([]);
      showSuccessStatus("Class saved to Fuseki.");
    } catch (err) {
      if (
        err instanceof OntologyApiError &&
        err.status === 422 &&
        err.violations
      ) {
        setViolations(err.violations);
        showWarningStatus("Class save blocked.");
      } else {
        setViolations([]);
        showWarningStatus("Class save failed.");
      }
    } finally {
      setSavingClass(false);
    }
  };

  const handleValidateStream = async (): Promise<void> => {
    setValidatingStream(true);
    showNeutralStatus(null);
    try {
      const result = await ontologyService.validateStream(engagementId, streamType);
      setViolations(result.violations);
      if (result.valid) {
        showSuccessStatus("Stream valid.");
      } else {
        showWarningStatus(
          `${result.violations.length} issue${result.violations.length === 1 ? "" : "s"} found.`,
        );
      }
    } catch {
      showWarningStatus("Validate stream failed.");
    } finally {
      setValidatingStream(false);
    }
  };

  const handleGoalLink = async (
    teleologyRowId: string,
    action: "link" | "unlink",
  ): Promise<void> => {
    if (!selectedClass || !selectedClassEditable) {
      return;
    }
    setLinking(true);
    try {
      const updated =
        action === "link"
          ? await ontologyService.linkGoal(
              engagementId,
              streamType,
              selectedClass.uri,
              teleologyRowId,
            )
          : await ontologyService.unlinkGoal(
              engagementId,
              streamType,
              selectedClass.uri,
              teleologyRowId,
            );
      applyClassUpdate(updated);
      showNeutralStatus(
        action === "link"
          ? `${updated.label} now supports the selected goal.`
          : "Goal link removed.",
      );
    } catch (err) {
      setError(
        err instanceof OntologyApiError ? err.message : "Goal link failed.",
      );
    } finally {
      setLinking(false);
    }
  };

  const handleLink = async (taskId: string): Promise<void> => {
    if (!selectedClass || !selectedClassEditable) {
      return;
    }

    setLinking(true);
    try {
      const updated = await ontologyService.linkBpmnElement(
        engagementId,
        streamType,
        selectedClass.uri,
        taskId,
      );
      setGraph((current) =>
        current
          ? {
              ...current,
              classes: current.classes.map((item) =>
                item.uri === updated.uri ? updated : item,
              ),
            }
          : current,
      );
      setSelectedClass(updated);
      setSelectedTaskId(taskId);
      showNeutralStatus(`Linked ${taskId} to ${updated.label}.`);
    } catch (err) {
      setError(err instanceof OntologyApiError ? err.message : "Link failed.");
    } finally {
      setLinking(false);
    }
  };

  const handleUnlink = async (
    taskId: string,
    classUri: string,
  ): Promise<void> => {
    if (!selectedClassEditable) {
      return;
    }

    setLinking(true);
    try {
      const updated = await ontologyService.unlinkBpmnElement(
        engagementId,
        streamType,
        classUri,
        taskId,
      );
      setGraph((current) =>
        current
          ? {
              ...current,
              classes: current.classes.map((item) =>
                item.uri === updated.uri ? updated : item,
              ),
            }
          : current,
      );
      if (selectedClass?.uri === classUri) {
        setSelectedClass(updated);
      }
      showNeutralStatus(`Unlinked ${taskId}.`);
    } catch (err) {
      setError(err instanceof OntologyApiError ? err.message : "Unlink failed.");
    } finally {
      setLinking(false);
    }
  };

  if (loading) {
    return (
      <div className="rounded-lg border border-border bg-card p-8 text-sm text-muted-foreground">
        Loading ontology from Fuseki…
      </div>
    );
  }

  if (error || !graph) {
    return (
      <div className="mx-auto max-w-2xl space-y-4 rounded-xl border border-amber-500/30 bg-amber-500/5 p-6">
        <div className="flex items-start gap-3">
          <AlertCircle className="mt-0.5 size-5 text-amber-500" />
          <div>
            <p className="font-medium">Ontology service unavailable</p>
            <p className="mt-1 text-sm text-muted-foreground">{error}</p>
            <pre className="mt-3 rounded-md bg-muted/40 p-3 font-mono text-xs">
              docker compose up fuseki api
            </pre>
          </div>
        </div>
        <Button size="sm" className="gap-2" onClick={() => void loadData()}>
          <RefreshCw className="size-4" />
          Retry
        </Button>
      </div>
    );
  }

  return (
    <div className="mx-auto flex max-w-[1600px] flex-col gap-4">
      <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <StreamTabs
          engagementId={engagementId}
          loadedStreams={loadedStreams}
          activeStream={streamType}
        />
        <div className="flex items-center gap-3">
          <div className="flex items-center gap-2 text-xs text-muted-foreground">
            <span
              className={
                apiOnline ? "text-emerald-500" : "text-amber-500"
              }
            >
              Fuseki {apiOnline ? "online" : "degraded"}
            </span>
            <span className="hidden font-mono lg:inline">{graph.graphUri}</span>
          </div>
          <Button
            size="sm"
            variant="outline"
            className="gap-2"
            disabled={validatingStream}
            onClick={() => void handleValidateStream()}
          >
            {validatingStream ? (
              <Loader2 className="size-4 animate-spin" />
            ) : (
              <CheckCircle2 className="size-4" />
            )}
            Validate stream
          </Button>
          <Link
            href={`/engagements/${engagementId}/teleology`}
            className={cn(buttonVariants({ size: "sm" }), "gap-2")}
          >
            Continue to teleology
            <ArrowRight className="size-4" />
          </Link>
        </div>
      </div>

      {triggerBanner ? (
        <AgentTriggerBanner
          message={triggerBanner}
          onDismiss={() => setTriggerBanner(null)}
        />
      ) : null}
      {statusMessage ? (
        <p
          className={cn(
            "rounded-md border p-3 text-sm",
            statusTone === "warning"
              ? "border-amber-500/40 bg-amber-500/5 text-amber-600 dark:text-amber-400"
              : statusTone === "success"
                ? "border-emerald-500/40 bg-emerald-500/5 text-emerald-600 dark:text-emerald-400"
                : "border-border/60 bg-muted/20 text-muted-foreground",
          )}
        >
          {statusMessage}
        </p>
      ) : null}
      <ShaclViolationsPanel violations={violations} />

      <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_380px]">
        <div className="space-y-4">
          <OwlGraphViewer
            classes={graph.classes}
            edges={graph.edges}
            selectedUri={selectedClass?.uri ?? null}
            highlightBpmnId={selectedTaskId}
            onSelect={(owlClass) => {
              setSelectedClass(owlClass);
              if (owlClass.linkedBpmnElements[0]) {
                setSelectedTaskId(owlClass.linkedBpmnElements[0]);
              }
            }}
          />
          <OwlClassTree
            classes={graph.classes}
            selectedUri={selectedClass?.uri ?? null}
            highlightBpmnId={selectedTaskId}
            onSelect={(owlClass) => {
              setSelectedClass(owlClass);
              if (owlClass.linkedBpmnElements[0]) {
                setSelectedTaskId(owlClass.linkedBpmnElements[0]);
              }
            }}
          />
          <OwlClassPanel
            owlClass={selectedClass}
            canEdit={selectedClassEditable}
            saving={savingClass}
            onSave={(updates) => void handleSaveClass(updates)}
          />
          <FunctionUnitLegend compact />
        </div>

        <div className="min-h-[640px] space-y-4">
          <AiLinkSuggestionsPanel
            bpmnLinks={bpmnLinkSuggestions}
            conceptMappings={conceptMappingSuggestions}
            canEdit={canEditAll}
            drafting={draftingLinks}
            applying={linking}
            onDraft={() => void handleDraftLinksWithAi()}
            onApplyBpmnLink={(proposal) => void handleApplyBpmnLink(proposal)}
            onApplyConceptMapping={(proposal) =>
              void handleApplyConceptMapping(proposal)
            }
            onDismissBpmnLink={(proposal) =>
              setBpmnLinkSuggestions((current) =>
                current.filter(
                  (item) =>
                    !(
                      item.classUri === proposal.classUri &&
                      item.taskId === proposal.taskId
                    ),
                ),
              )
            }
            onDismissConceptMapping={(proposal) =>
              setConceptMappingSuggestions((current) =>
                current.filter(
                  (item) =>
                    !(
                      item.classUri === proposal.classUri &&
                      item.conceptUri === proposal.conceptUri
                    ),
                ),
              )
            }
          />
          <ThesaurusPanel
            selectedClass={selectedClass}
            canEdit={selectedClassEditable}
            canPromote={canEditAll}
            mapping={linking}
            onMap={(conceptUri) => void handleMapConcept(conceptUri)}
            onUnmap={(conceptUri) => void handleUnmapConcept(conceptUri)}
            onPromote={(conceptUri) => void handlePromoteSeed(conceptUri)}
            onDemote={(conceptUri) => void handleDemoteSeed(conceptUri)}
          />
          <BpmnLinkPanel
            tasks={tasks}
            classes={graph.classes}
            selectedClassUri={selectedClass?.uri ?? null}
            selectedTaskId={selectedTaskId}
            canEdit={selectedClassEditable}
            linking={linking}
            onSelectTask={(taskId) => {
              setSelectedTaskId(taskId);
              const linked = graph.classes.find((item) =>
                item.linkedBpmnElements.includes(taskId),
              );
              if (linked) {
                setSelectedClass(linked);
              }
            }}
            onLink={(taskId) => void handleLink(taskId)}
            onUnlink={(taskId, classUri) => void handleUnlink(taskId, classUri)}
          />
          <ObjectivesContextPanel
            engagementId={engagementId}
            streamType={streamType}
            functionUnit={selectedClass?.functionUnit}
            rows={teleologyRows}
            linkedGoalIds={selectedClass?.supportsGoals ?? []}
            classUri={selectedClass?.uri}
            canLink={selectedClassEditable}
            onLinkGoal={(rowId) => void handleGoalLink(rowId, "link")}
          />
          <GoalLinkPanel
            teleologyRows={teleologyRows}
            selectedClass={selectedClass}
            canEdit={selectedClassEditable}
            linking={linking}
            onLink={(rowId) => void handleGoalLink(rowId, "link")}
            onUnlink={(rowId) => void handleGoalLink(rowId, "unlink")}
          />
        </div>
      </div>
    </div>
  );
}
