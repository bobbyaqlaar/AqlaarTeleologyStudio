"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { CheckCircle2, Loader2 } from "lucide-react";
import {
  OntologyApiError,
  ontologyService,
} from "@/lib/api/ontology-service";
import {
  runWorkspaceLoad,
  workspaceKindForPayload,
  type WorkspaceLoadKind,
} from "@/lib/api/workspace-load";
import { WorkspaceLoadSwitch } from "@/components/engagements/workspace-load-switch";
import {
  agentService,
  type ConceptProposal,
  type LinkProposal,
} from "@/lib/api/agent-service";
import { agentTriggerService } from "@/lib/api/agent-trigger-service";
import { primaryBeforeDraft } from "@/lib/primary-before-draft";
import { AgentTriggerBanner } from "@/components/ai/agent-trigger-banner";
import { processService } from "@/lib/services/process-service";
import { teleologyService } from "@/lib/services/teleology-service";
import { StreamTabs } from "@/components/streams/stream-tabs";
import { OwlGraphViewer } from "@/components/ontology/owl-graph-viewer";
import { OwlClassTree } from "@/components/ontology/owl-class-tree";
import { OwlClassPanel } from "@/components/ontology/owl-class-panel";
import { ShaclViolationsPanel } from "@/components/ontology/shacl-violations-panel";
import { BpmnLinkPanel } from "@/components/ontology/bpmn-link-panel";
import { missingProcessLinks } from "@/lib/process/process-targets";
import {
  type OntologyActionKind,
  type SlowNoticeTimers,
  describeActionFailure,
  describeActionRefused,
  describeSlowAction,
  describeSlowWork,
  runWithSlowNotice,
} from "@/lib/ontology/action-outcome";
import {
  BLANK_CONCEPT,
  type ConceptFields,
  changedConceptFields,
  describeConceptFailure,
  describeRemovalFailure,
} from "@/lib/ontology/concept-form";
import { resolveEnterpriseFunctions } from "@/lib/constants/function-units";
import { useSaveOnLeave } from "@/lib/navigation/use-save-on-leave";
import { GoalLinkPanel } from "@/components/ontology/goal-link-panel";
import { ThesaurusPanel } from "@/components/ontology/thesaurus-panel";
import { AiLinkSuggestionsPanel } from "@/components/ontology/ai-link-suggestions-panel";
import { AddConceptPanel } from "@/components/ontology/add-concept-panel";
import {
  type ConceptAnswer,
  ConceptAnswerView,
} from "@/components/ontology/concept-fields";
import { RemoveConceptDialog } from "@/components/ontology/remove-concept-dialog";
import { TechnicalDetails } from "@/components/ontology/technical-details";
import { StatusBanner } from "@/components/shared/status-banner";
import { Button } from "@/components/ui/button";
import { notifyWizardProgressChanged } from "@/lib/constants/navigation";
import type { StreamDisplayInfo } from "@/lib/process/current-flow-model";
import { useRole } from "@/lib/context/role-context";
import type {
  EnterpriseFunction,
  FunctionalUnit,
  Industry,
  OntologyGraph,
  OwlClass,
  ProcessOrigin,
  ShaclViolation,
  TeleologyRow,
} from "@/lib/types";
import { cn } from "@/lib/utils";

type InspectorTab = "details" | "ai" | "links";
type BannerState = {
  variant: "info" | "success" | "warning" | "error";
  message: string;
  /** PB-127: who wrote this. Carried by the message, not fixed to the slot. */
  title?: string;
} | null;

interface OntologyWorkspaceProps {
  engagementId: string;
  streamType: string;
  loadedStreams: string[];
  streamDisplays?: StreamDisplayInfo[];
  industry?: Industry;
  functionUnits?: FunctionalUnit[];
  enterpriseFunctions?: EnterpriseFunction[];
  streamOrigin?: ProcessOrigin;
}

/** PB-125: the real clock, injected so `runWithSlowNotice` stays testable. */
const BROWSER_TIMERS: SlowNoticeTimers = {
  setTimer: (fn, ms) => window.setTimeout(fn, ms),
  clearTimer: (handle) => {
    window.clearTimeout(handle as number);
  },
};

export function OntologyWorkspace({
  engagementId,
  streamType,
  loadedStreams,
  streamDisplays,
  industry = "generic",
  functionUnits,
  enterpriseFunctions,
  streamOrigin = "native",
}: OntologyWorkspaceProps): React.ReactNode {
  const { canEditAll, canEditElement } = useRole();
  const [graph, setGraph] = useState<OntologyGraph | null>(null);
  const [tasks, setTasks] = useState<
    Array<{ id: string; name: string; functionUnit?: string }>
  >([]);
  const [teleologyRows, setTeleologyRows] = useState<TeleologyRow[]>([]);
  const [selectedClass, setSelectedClass] = useState<OwlClass | null>(null);
  const [selectedTaskId, setSelectedTaskId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadKind, setLoadKind] = useState<WorkspaceLoadKind>("ok");
  const [apiOnline, setApiOnline] = useState(true);
  // S16: both concept forms keep their text here, so a refresh of the graph or
  // another inspector tab does not drop it.
  const [conceptDraft, setConceptDraft] = useState<{
    uri: string;
    fields: ConceptFields;
  } | null>(null);
  const [newConcept, setNewConcept] = useState<ConceptFields | null>(null);
  const [conceptAnswer, setConceptAnswer] = useState<ConceptAnswer | null>(null);
  const [savingConcept, setSavingConcept] = useState(false);
  const [removing, setRemoving] = useState<OwlClass | null>(null);
  const conceptAnswerBox = useRef<HTMLDivElement>(null);
  const [validatingStream, setValidatingStream] = useState(false);
  const [linking, setLinking] = useState(false);
  // PB-125: which concept's control is working, so a slow promote looks like a
  // slow promote instead of a dead button.
  const [pendingAction, setPendingAction] = useState<{
    kind: OntologyActionKind;
    conceptUri: string;
  } | null>(null);
  const [draftingLinks, setDraftingLinks] = useState(false);
  const [bpmnLinkSuggestions, setBpmnLinkSuggestions] = useState<LinkProposal[]>(
    [],
  );
  const [conceptMappingSuggestions, setConceptMappingSuggestions] = useState<
    ConceptProposal[]
  >([]);
  const [violations, setViolations] = useState<ShaclViolation[]>([]);
  // PB-127: two slots, by author. `actionBanner` is the result of something
  // the consultant just did; `backgroundBanner` is news from work they did not
  // start. One slot held both, so a drafting agent's failure arriving ~25s
  // after the page settled could replace "Promoted seed for …" — or be
  // replaced by it.
  const [actionBanner, setActionBanner] = useState<BannerState>(null);
  const [backgroundBanner, setBackgroundBanner] = useState<BannerState>(null);
  const [inspectorTab, setInspectorTab] = useState<InspectorTab>("details");
  const [triggerBanner, setTriggerBanner] = useState<string | null>(null);
  const autoLinksTriggered = useRef(false);
  const loadGeneration = useRef(0);
  const isCustomOrigin = streamOrigin === "custom";

  const showNeutralStatus = (message: string | null): void => {
    setActionBanner(message ? { variant: "info", message } : null);
  };

  const showSuccessStatus = (message: string): void => {
    setActionBanner({ variant: "success", message });
  };

  const showWarningStatus = (message: string): void => {
    setActionBanner({ variant: "warning", message });
  };

  /**
   * News from a job the consultant did not start. Its own slot, and its own
   * author named on the screen: `StatusBanner` already takes a `title`, so the
   * author is a heading rather than a prefix glued onto the message, and it
   * travels with the message so a second background writer cannot inherit the
   * first one's name.
   */
  const showBackgroundWarning = (author: string, message: string): void => {
    setBackgroundBanner({ variant: "warning", title: author, message });
  };

  /**
   * PB-127 — the same deadline notice for work that is not a concept action.
   *
   * PB-125 gave the four thesaurus actions a notice at eight seconds. The
   * seven handlers below write to the same API, and its measured worst case
   * (000 after 120.1s under contention, 3.0s idle) is a property of that API,
   * not of one route. `handleDraftLinksWithAi` is deliberately not here: it
   * takes ~195s with a local model and has its own in-flight state, so an
   * eight-second notice would be noise and a two-hundred-second one would be
   * a number invented from one run.
   */
  const withSlowNotice = <T,>(
    gerund: string,
    run: () => Promise<T>,
    show: (message: string) => void = showWarningStatus,
  ): Promise<T> =>
    runWithSlowNotice({
      run,
      onSlow: (elapsedMs) => show(describeSlowWork(gerund, elapsedMs)),
      timers: BROWSER_TIMERS,
    });

  const loadData = useCallback(async (): Promise<void> => {
    const generation = loadGeneration.current + 1;
    loadGeneration.current = generation;
    setLoading(true);
    await runWorkspaceLoad(
      async () => {
        const health = await ontologyService.health();
        setApiOnline(health.fuseki);

        // Baseline graph init is consultant-only; stakeholders read the existing graph.
        if (canEditAll) {
          await ontologyService.initialize(engagementId, streamType, industry);
        }
        const [graphData, taskData, teleologyData] = await Promise.all([
          ontologyService.getGraph(engagementId, streamType),
          processService.listTasks(engagementId, streamType),
          teleologyService.getMatrix(engagementId),
        ]);

        const { primary, draftSettled } = await primaryBeforeDraft(
          async () => ({ graphData, taskData, teleologyData }),
          async (loaded) => {
            if (!canEditAll || autoLinksTriggered.current) {
              return;
            }
            autoLinksTriggered.current = true;
            const trigger = await agentTriggerService.onOntologyGraphReady(
              engagementId,
              streamType,
              loaded.graphData.classes.length,
            );
            if (!trigger || generation !== loadGeneration.current) {
              return;
            }
            setBpmnLinkSuggestions(trigger.bpmnLinks);
            setConceptMappingSuggestions(trigger.conceptMappings);
            setTriggerBanner(trigger.message);
          },
        );

        setGraph(primary.graphData);
        setTasks(primary.taskData);
        setTeleologyRows(
          primary.teleologyData.rows.filter((row) => row.streamType === streamType),
        );
        setSelectedClass((current) => {
          if (!current) {
            return primary.graphData.classes[0] ?? null;
          }
          return (
            primary.graphData.classes.find((item) => item.uri === current.uri) ??
            primary.graphData.classes[0] ??
            null
          );
        });
        void draftSettled.then((message) => {
          if (!message || generation !== loadGeneration.current) {
            return;
          }
          showBackgroundWarning(
            "Automatic link draft",
            `${message}. Nothing you did caused this, and nothing you did ` +
              `was lost.`,
          );
        });
      },
      (kind) => {
        setLoadKind(kind);
        if (kind !== "ok") {
          setApiOnline(false);
        }
      },
    );
    setLoading(false);
  }, [engagementId, streamType, industry, canEditAll]);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      void loadData();
    }, 0);
    return () => window.clearTimeout(timer);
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
      showWarningStatus("Only a consultant can draft links with AI.");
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
      showWarningStatus(
        "That proposal is for a class in a function unit you cannot edit.",
      );
      return;
    }
    setLinking(true);
    try {
      await withSlowNotice("Applying the step link", async () => {
        await ontologyService.linkBpmnElement(
          engagementId,
          streamType,
          proposal.classUri,
          proposal.taskId,
        );
        await refreshGraph();
      });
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
      showWarningStatus(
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
      showWarningStatus(
        "That proposal is for a class in a function unit you cannot edit.",
      );
      return;
    }
    setLinking(true);
    try {
      await withSlowNotice("Applying the concept mapping", async () => {
        await ontologyService.mapConcept(
          engagementId,
          streamType,
          proposal.classUri,
          proposal.conceptUri,
        );
        await refreshGraph();
      });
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
      showWarningStatus(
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
    setSelectedClass((current) =>
      current?.uri === updated.uri ? updated : current,
    );
  };

  /**
   * PB-125 — one way through, and no exit without a word.
   *
   * The four thesaurus actions were four copies of the same shape, and each
   * copy had three exits: success, caught failure, and a bare `return` from
   * the guard. The guard said nothing, and neither did a request that never
   * settled — which is what a promote looked like when the server took two
   * minutes to answer. Every exit here speaks, including the 8-second mark.
   */
  const runConceptAction = async (options: {
    kind: OntologyActionKind;
    conceptUri: string;
    allowed: boolean;
    run: (target: OwlClass) => Promise<OwlClass>;
    success: (updated: OwlClass) => string;
  }): Promise<void> => {
    const { kind, conceptUri, allowed, run, success } = options;
    const target = selectedClass;
    if (!target) {
      showWarningStatus(describeActionRefused(kind, "no-selection"));
      return;
    }
    if (!allowed) {
      showWarningStatus(describeActionRefused(kind, "not-editable"));
      return;
    }
    setLinking(true);
    setPendingAction({ kind, conceptUri });
    try {
      const updated = await runWithSlowNotice({
        run: () => run(target),
        onSlow: (elapsedMs) =>
          showWarningStatus(describeSlowAction(kind, elapsedMs)),
        timers: BROWSER_TIMERS,
      });
      applyClassUpdate(updated);
      showNeutralStatus(success(updated));
    } catch (err) {
      showWarningStatus(
        describeActionFailure(
          kind,
          err instanceof OntologyApiError ? err.message : null,
        ),
      );
    } finally {
      setPendingAction(null);
      setLinking(false);
    }
  };

  const handleMapConcept = (conceptUri: string): Promise<void> =>
    runConceptAction({
      kind: "map",
      conceptUri,
      allowed: selectedClassEditable,
      run: (target) =>
        ontologyService.mapConcept(
          engagementId,
          streamType,
          target.uri,
          conceptUri,
        ),
      success: (updated) => `Mapped ${updated.label} to thesaurus concept.`,
    });

  const handleUnmapConcept = (conceptUri: string): Promise<void> =>
    runConceptAction({
      kind: "unmap",
      conceptUri,
      allowed: selectedClassEditable,
      run: (target) =>
        ontologyService.unmapConcept(
          engagementId,
          streamType,
          target.uri,
          conceptUri,
        ),
      success: () => "Concept mapping removed.",
    });

  const handlePromoteSeed = (conceptUri: string): Promise<void> =>
    runConceptAction({
      kind: "promote",
      conceptUri,
      allowed: canEditAll,
      run: (target) =>
        ontologyService.promoteSeed(
          engagementId,
          streamType,
          target.uri,
          conceptUri,
        ),
      success: (updated) => `Promoted seed for ${updated.label}.`,
    });

  const handleDemoteSeed = (conceptUri: string): Promise<void> =>
    runConceptAction({
      kind: "demote",
      conceptUri,
      allowed: canEditAll,
      run: (target) =>
        ontologyService.demoteSeed(
          engagementId,
          streamType,
          target.uri,
          conceptUri,
        ),
      success: (updated) => `Demoted seed for ${updated.label}.`,
    });

  const draftedConcept =
    graph?.classes.find((item) => item.uri === conceptDraft?.uri) ?? null;
  // Neither counts for someone who may not save it, or they could not leave.
  const conceptChanges =
    draftedConcept &&
    conceptDraft &&
    canEditElement(draftedConcept.functionUnit)
      ? changedConceptFields(draftedConcept, conceptDraft.fields)
      : null;
  const unsavedNew =
    canEditAll && newConcept?.label.trim() ? newConcept : null;

  /** Stores the open changes to a concept, if any. Throws when refused. */
  const saveConceptDraft = async (
    place: ConceptAnswer["place"],
  ): Promise<OwlClass | null> => {
    if (!draftedConcept || !conceptChanges) {
      setConceptDraft(null);
      return null;
    }
    const updated = await withSlowNotice(
      "Saving the concept",
      () =>
        ontologyService.updateClass(
          engagementId,
          streamType,
          draftedConcept.uri,
          conceptChanges,
        ),
      (message) =>
        setConceptAnswer({ place, variant: "warning", message, violations: [] }),
    );
    applyClassUpdate(updated);
    setConceptDraft(null);
    setViolations([]);
    notifyWizardProgressChanged();
    return updated;
  };

  /** Stores the new concept and selects it. Throws when refused. */
  const addNewConcept = async (fields: ConceptFields): Promise<OwlClass> => {
    const created = await withSlowNotice(
      "Adding the concept",
      () => ontologyService.createClass(engagementId, streamType, fields),
      (message) =>
        setConceptAnswer({
          place: "add",
          variant: "warning",
          message,
          violations: [],
        }),
    );
    setGraph((current) =>
      current ? { ...current, classes: [created, ...current.classes] } : current,
    );
    setSelectedClass(created);
    setNewConcept(null);
    setViolations([]);
    notifyWizardProgressChanged();
    return created;
  };

  const showConceptAnswer = (answer: ConceptAnswer): void => {
    setInspectorTab("details");
    setConceptAnswer(answer);
  };

  /**
   * Runs `action` with the open changes to a concept saved first. If they
   * cannot be saved it does not run, and the answer says what is `undone`.
   */
  const saveConceptThen = async (
    place: ConceptAnswer["place"],
    undone: string,
    action: (saved: OwlClass | null) => Promise<void> | void,
  ): Promise<void> => {
    if (savingConcept) {
      return;
    }
    setSavingConcept(true);
    setConceptAnswer(null);
    let reason = conceptChanges
      ? `${undone}, because your changes to “${draftedConcept?.label}” are not saved`
      : undone;
    try {
      const saved = await saveConceptDraft(place);
      reason = undone;
      await action(saved);
    } catch (error: unknown) {
      showConceptAnswer({ place, ...describeConceptFailure(reason, error) });
    } finally {
      setSavingConcept(false);
    }
  };

  const savedToo = (saved: OwlClass | null): string =>
    saved ? ` Your changes to “${saved.label}” were saved.` : "";

  const handleSaveConcept = (): Promise<void> =>
    saveConceptThen("concept", "Nothing was changed", () =>
      showConceptAnswer({
        place: "concept",
        variant: "success",
        message: "Business concept saved.",
        violations: [],
      }),
    );

  const handleAddConcept = (fields: ConceptFields): Promise<void> =>
    saveConceptThen("add", "The concept was not added", async (saved) => {
      const created = await addNewConcept(fields);
      showConceptAnswer({
        place: "add",
        variant: "success",
        message: `Added “${created.label}”.${savedToo(saved)}`,
        violations: [],
      });
    });

  /** Takes a concept that is gone from the store off the screen too. */
  const dropConcept = (uri: string): void => {
    const rest = graph?.classes.filter((item) => item.uri !== uri) ?? [];
    setGraph((current) =>
      current
        ? {
            ...current,
            classes: current.classes.filter((item) => item.uri !== uri),
          }
        : current,
    );
    setSelectedClass(rest[0] ?? null);
    setBpmnLinkSuggestions((current) =>
      current.filter((item) => item.classUri !== uri),
    );
    setConceptMappingSuggestions((current) =>
      current.filter((item) => item.classUri !== uri),
    );
    setViolations([]);
    notifyWizardProgressChanged();
  };

  const handleRemoveConcept = async (concept: OwlClass): Promise<void> => {
    if (savingConcept) {
      return;
    }
    setSavingConcept(true);
    setConceptAnswer(null);
    try {
      await withSlowNotice(
        "Removing the concept",
        () => ontologyService.removeClass(engagementId, streamType, concept.uri),
        (message) =>
          setConceptAnswer({
            place: "concept",
            variant: "warning",
            message,
            violations: [],
          }),
      );
      dropConcept(concept.uri);
      showConceptAnswer({
        place: "concept",
        variant: "success",
        message: `Removed “${concept.label}”.`,
        violations: [],
      });
    } catch (error: unknown) {
      if (error instanceof OntologyApiError && error.status === 404) {
        // Someone else removed it. If the list cannot be read, the answer stays.
        await refreshGraph().catch(() => undefined);
      }
      showConceptAnswer({
        place: "concept",
        ...describeRemovalFailure(concept.label, error),
      });
    } finally {
      setSavingConcept(false);
      setRemoving(null);
    }
  };

  const selectConcept = async (
    owlClass: OwlClass,
    taskId?: string,
  ): Promise<void> => {
    if (owlClass.uri === selectedClass?.uri) {
      if (taskId) {
        setSelectedTaskId(taskId);
      }
      return;
    }
    await saveConceptThen(
      "concept",
      `“${owlClass.label}” was not opened`,
      (saved) => {
        setSelectedClass(owlClass);
        if (taskId) {
          setSelectedTaskId(taskId);
        }
        if (saved) {
          showConceptAnswer({
            place: "concept",
            variant: "success",
            message: savedToo(saved).trim(),
            violations: [],
          });
        }
      },
    );
  };

  const selectAndShowDetails = (owlClass: OwlClass): void => {
    setInspectorTab("details");
    void selectConcept(owlClass, owlClass.linkedBpmnElements[0]);
  };

  const saveBothConcepts = async (): Promise<void> => {
    await saveConceptDraft("concept");
    if (unsavedNew) {
      await addNewConcept(unsavedNew);
    }
  };

  useSaveOnLeave({
    unsaved: conceptChanges !== null || unsavedNew !== null,
    busy: savingConcept,
    saveThen: (open) =>
      saveConceptThen(
        unsavedNew ? "add" : "concept",
        "This page stays open",
        async () => {
          if (unsavedNew) {
            await addNewConcept(unsavedNew);
          }
          open();
        },
      ),
    save: saveBothConcepts,
  });

  const handleValidateStream = async (): Promise<void> => {
    if (savingConcept) {
      return;
    }
    setValidatingStream(true);
    showNeutralStatus(null);
    setSavingConcept(true);
    try {
      await saveConceptDraft("concept");
    } catch (error: unknown) {
      const { violations: broken, ...failure } = describeConceptFailure(
        "The data model was not validated, because your changes to " +
          `“${draftedConcept?.label}” are not saved`,
        error,
      );
      setActionBanner(failure);
      setViolations(broken);
      setValidatingStream(false);
      return;
    } finally {
      setSavingConcept(false);
    }
    try {
      const result = await withSlowNotice("Validating the data model", () =>
        ontologyService.validateStream(engagementId, streamType),
      );
      setViolations(result.violations);
      if (result.valid) {
        showSuccessStatus("Data model looks consistent.");
      } else {
        showWarningStatus(
          `${result.violations.length} issue${result.violations.length === 1 ? "" : "s"} found.`,
        );
      }
    } catch {
      showWarningStatus("Could not validate the data model.");
    } finally {
      setValidatingStream(false);
    }
  };

  const handleGoalLink = async (
    teleologyRowId: string,
    action: "link" | "unlink",
  ): Promise<void> => {
    if (!selectedClass) {
      showWarningStatus("Select a class before you link it to a goal.");
      return;
    }
    if (!selectedClassEditable) {
      showWarningStatus("You cannot link a goal on this class.");
      return;
    }
    setLinking(true);
    try {
      const updated = await withSlowNotice(
        action === "link" ? "Linking the goal" : "Removing the goal link",
        () =>
          action === "link"
            ? ontologyService.linkGoal(
                engagementId,
                streamType,
                selectedClass.uri,
                teleologyRowId,
              )
            : ontologyService.unlinkGoal(
                engagementId,
                streamType,
                selectedClass.uri,
                teleologyRowId,
              ),
      );
      applyClassUpdate(updated);
      showNeutralStatus(
        action === "link"
          ? `${updated.label} now supports the selected goal.`
          : "Goal link removed.",
      );
    } catch (err) {
      showWarningStatus(
        err instanceof OntologyApiError ? err.message : "Goal link failed.",
      );
    } finally {
      setLinking(false);
    }
  };

  const handleLink = async (taskId: string): Promise<void> => {
    if (!selectedClass) {
      showWarningStatus("Select a class before you link it to a step.");
      return;
    }
    if (!selectedClassEditable) {
      showWarningStatus("You cannot link a step on this class.");
      return;
    }

    setLinking(true);
    try {
      const updated = await withSlowNotice("Linking the step", () =>
        ontologyService.linkBpmnElement(
          engagementId,
          streamType,
          selectedClass.uri,
          taskId,
        ),
      );
      applyClassUpdate(updated);
      setSelectedTaskId(taskId);
      showNeutralStatus(`Linked ${taskId} to ${updated.label}.`);
    } catch (err) {
      showWarningStatus(err instanceof OntologyApiError ? err.message : "Link failed.");
    } finally {
      setLinking(false);
    }
  };

  const handleUnlink = async (
    taskId: string,
    classUri: string,
  ): Promise<void> => {
    if (!selectedClassEditable) {
      showWarningStatus("You cannot unlink a step on this class.");
      return;
    }

    setLinking(true);
    try {
      const updated = await withSlowNotice("Removing the step link", () =>
        ontologyService.unlinkBpmnElement(
          engagementId,
          streamType,
          classUri,
          taskId,
        ),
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
      showWarningStatus(err instanceof OntologyApiError ? err.message : "Unlink failed.");
    } finally {
      setLinking(false);
    }
  };

  if (loading || loadKind !== "ok" || !graph) {
    return (
      <WorkspaceLoadSwitch
        loading={loading}
        kind={workspaceKindForPayload(loadKind, graph != null)}
        onRetry={() => void loadData()}
        loadingMessage="Loading data model…"
      />
    );
  }

  const directory = resolveEnterpriseFunctions(
    enterpriseFunctions,
    functionUnits,
  );
  const answerAt = (place: ConceptAnswer["place"]): React.ReactNode =>
    conceptAnswer?.place === place ? (
      <ConceptAnswerView answer={conceptAnswer} />
    ) : null;

  return (
    <div className="mx-auto flex max-w-[1600px] flex-col gap-4">
      <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <StreamTabs
          engagementId={engagementId}
          loadedStreams={loadedStreams}
          activeStream={streamType}
          streamDisplays={streamDisplays}
        />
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
          Validate data model
        </Button>
      </div>

      <TechnicalDetails summary="Technical details (data service)">
        <p className="text-xs text-muted-foreground">
          Data service{" "}
          <span
            className={
              apiOnline
                ? "text-status-success-foreground"
                : "text-status-warning-foreground"
            }
          >
            {apiOnline ? "online" : "unavailable"}
          </span>
        </p>
        <p className="break-all font-mono text-[10px] text-muted-foreground">
          {graph.graphUri}
        </p>
      </TechnicalDetails>

      {triggerBanner ? (
        <AgentTriggerBanner
          message={triggerBanner}
          onDismiss={() => setTriggerBanner(null)}
        />
      ) : null}
      {actionBanner ? (
        <StatusBanner
          variant={actionBanner.variant}
          message={actionBanner.message}
          onDismiss={() => setActionBanner(null)}
        />
      ) : null}
      {backgroundBanner ? (
        <StatusBanner
          variant={backgroundBanner.variant}
          title={backgroundBanner.title}
          message={backgroundBanner.message}
          onDismiss={() => setBackgroundBanner(null)}
        />
      ) : null}
      <ShaclViolationsPanel violations={violations} />

      {isCustomOrigin && graph.classes.length <= 1 ? (
        <StatusBanner
          variant="info"
          message={
            canEditAll
              ? "Custom process — add business concepts here, with “Add business concept” under Details."
              : "Custom process — a consultant adds the business concepts here."
          }
        />
      ) : null}

      <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_380px]">
        <div className="space-y-4">
          <p className="text-sm text-muted-foreground">
            Relationship graph of business concepts for this process. Click a
            node to inspect and link it.
          </p>
          <OwlGraphViewer
            classes={graph.classes}
            edges={graph.edges}
            selectedUri={selectedClass?.uri ?? null}
            highlightBpmnId={selectedTaskId}
            onSelect={selectAndShowDetails}
          />
          <OwlClassTree
            classes={graph.classes}
            selectedUri={selectedClass?.uri ?? null}
            highlightBpmnId={selectedTaskId}
            onSelect={selectAndShowDetails}
          />
        </div>

        <div className="flex min-h-[640px] flex-col gap-3">
          <div
            role="tablist"
            aria-label="Data Model inspector"
            className="inline-flex overflow-hidden rounded-md border border-border"
          >
            {(
              [
                { id: "details", label: "Details" },
                {
                  id: "ai",
                  label:
                    bpmnLinkSuggestions.length +
                      conceptMappingSuggestions.length >
                    0
                      ? `AI (${bpmnLinkSuggestions.length + conceptMappingSuggestions.length})`
                      : "AI suggestions",
                },
                { id: "links", label: "Links" },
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

          {inspectorTab === "details" ? (
            <div className="space-y-4" role="tabpanel">
              {canEditAll ? (
                <AddConceptPanel
                  fields={newConcept}
                  directory={directory}
                  locked={savingConcept}
                  message={answerAt("add")}
                  onOpen={() => {
                    setConceptAnswer(null);
                    setNewConcept(BLANK_CONCEPT);
                  }}
                  onChange={setNewConcept}
                  onAdd={() => {
                    if (newConcept) {
                      void handleAddConcept(newConcept);
                    }
                  }}
                  onCancel={() => {
                    setConceptAnswer(null);
                    setNewConcept(null);
                  }}
                />
              ) : null}
              <OwlClassPanel
                owlClass={selectedClass}
                draft={
                  conceptDraft?.uri === selectedClass?.uri
                    ? (conceptDraft?.fields ?? null)
                    : null
                }
                directory={directory}
                canEdit={selectedClassEditable}
                unsaved={conceptChanges !== null}
                locked={savingConcept}
                message={answerAt("concept")}
                messageRef={conceptAnswerBox}
                onChange={(fields) => {
                  if (selectedClass) {
                    setConceptDraft({ uri: selectedClass.uri, fields });
                  }
                }}
                onSave={() => void handleSaveConcept()}
                onDiscard={() => {
                  setConceptAnswer(null);
                  setConceptDraft(null);
                }}
                onRemove={
                  canEditAll && selectedClass?.addedByConsultant
                    ? () => setRemoving(selectedClass)
                    : null
                }
              />
              {removing ? (
                <RemoveConceptDialog
                  label={removing.label}
                  unsaved={conceptChanges !== null}
                  removing={savingConcept}
                  answer={conceptAnswerBox}
                  onRemove={() => void handleRemoveConcept(removing)}
                  onClose={() => setRemoving(null)}
                />
              ) : null}
              <ThesaurusPanel
                selectedClass={selectedClass}
                canEdit={selectedClassEditable}
                canPromote={canEditAll}
                mapping={linking}
                pending={pendingAction}
                onMap={(conceptUri) => void handleMapConcept(conceptUri)}
                onUnmap={(conceptUri) => void handleUnmapConcept(conceptUri)}
                onPromote={(conceptUri) => void handlePromoteSeed(conceptUri)}
                onDemote={(conceptUri) => void handleDemoteSeed(conceptUri)}
              />
            </div>
          ) : null}

          {inspectorTab === "ai" ? (
            <div role="tabpanel">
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
            </div>
          ) : null}

          {inspectorTab === "links" ? (
            <div className="space-y-4" role="tabpanel">
              <BpmnLinkPanel
                tasks={tasks}
                classes={graph.classes}
                selectedClassUri={selectedClass?.uri ?? null}
                selectedTaskId={selectedTaskId}
                missingLinks={missingProcessLinks(
                  selectedClass?.linkedBpmnElements ?? [],
                  new Set(tasks.map((task) => task.id)),
                )}
                canEdit={selectedClassEditable}
                linking={linking}
                onSelectTask={(taskId) => {
                  const linked = graph.classes.find((item) =>
                    item.linkedBpmnElements.includes(taskId),
                  );
                  if (linked) {
                    void selectConcept(linked, taskId);
                  } else {
                    setSelectedTaskId(taskId);
                  }
                }}
                onLink={(taskId) => void handleLink(taskId)}
                onUnlink={(taskId, classUri) =>
                  void handleUnlink(taskId, classUri)
                }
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
          ) : null}
        </div>
      </div>
    </div>
  );
}
