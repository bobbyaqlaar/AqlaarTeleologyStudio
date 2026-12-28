import type { ModelProvider } from "@/lib/ai/model-source";
import { apiFetch } from "@/lib/api/backend";
import type { Initiative, ProcessState, SolutionOption } from "@/lib/types";

export interface DraftTeleologyResult {
  engagementId: string;
  streamType: string;
  rows: Array<{
    id: string;
    functionUnit: string | null;
    action: "created" | "updated" | "skipped_not_draft";
  }>;
  source: ModelProvider;
}

export interface BridgeGapsResult {
  engagementId: string;
  streamType: string;
  options: SolutionOption[];
  source: ModelProvider;
}

export interface DraftInitiativesResult {
  engagementId: string;
  initiatives: Initiative[];
  /** `heuristic` or `heuristic+<model>`: read it with `lib/ai/model-source.ts`. */
  source: string;
  /** Candidates not stored: a person's draft already has that name. */
  leftOut: number;
}

export interface TagSuggestion {
  taskId: string;
  taskName: string;
  functionUnit: string;
  systems: string[];
  rationale: string;
}

export interface DraftProcessTagsResult {
  engagementId: string;
  streamType: string;
  suggestions: TagSuggestion[];
  source: string;
}

export interface LinkProposal {
  classUri: string;
  classLabel: string;
  taskId: string;
  taskName: string;
  rationale: string;
}

export interface ConceptProposal {
  classUri: string;
  classLabel: string;
  conceptUri: string;
  conceptLabel: string;
  rationale: string;
}

export interface DraftOntologyLinksResult {
  engagementId: string;
  streamType: string;
  bpmnLinks: LinkProposal[];
  conceptMappings: ConceptProposal[];
  source: string;
}

export type BpmnEditOperation = "add" | "remove" | "rename" | "reorder";

export interface BpmnEditProposal {
  op: BpmnEditOperation;
  taskId: string | null;
  afterTaskId: string | null;
  name: string | null;
  rationale: string;
}

export interface DraftBpmnEditsResult {
  engagementId: string;
  streamType: string;
  proposals: BpmnEditProposal[];
  source: ModelProvider;
}

/** Phase 2 drafting agents. API-only — agents have no mock fallback; the
 * caller surfaces failures so the consultant knows nothing was drafted. */
export const agentService = {
  draftTeleology(
    engagementId: string,
    streamType: string,
  ): Promise<DraftTeleologyResult> {
    return apiFetch<DraftTeleologyResult>(
      `/api/v1/agents/${engagementId}/${streamType}/draft-teleology`,
      { method: "POST" },
    );
  },

  bridgeGaps(
    engagementId: string,
    streamType: string,
  ): Promise<BridgeGapsResult> {
    return apiFetch<BridgeGapsResult>(
      `/api/v1/agents/${engagementId}/${streamType}/bridge-gaps`,
      { method: "POST" },
    );
  },

  draftInitiatives(engagementId: string): Promise<DraftInitiativesResult> {
    return apiFetch<DraftInitiativesResult>(
      `/api/v1/agents/${engagementId}/draft-initiatives`,
      { method: "POST" },
    );
  },

  draftProcessTags(
    engagementId: string,
    streamType: string,
  ): Promise<DraftProcessTagsResult> {
    return apiFetch<DraftProcessTagsResult>(
      `/api/v1/agents/${engagementId}/${streamType}/draft-process-tags`,
      { method: "POST" },
    );
  },

  draftOntologyLinks(
    engagementId: string,
    streamType: string,
  ): Promise<DraftOntologyLinksResult> {
    return apiFetch<DraftOntologyLinksResult>(
      `/api/v1/agents/${engagementId}/${streamType}/draft-ontology-links`,
      { method: "POST" },
    );
  },

  draftBpmnEdits(
    engagementId: string,
    streamType: string,
  ): Promise<DraftBpmnEditsResult> {
    return apiFetch<DraftBpmnEditsResult>(
      `/api/v1/agents/${engagementId}/${streamType}/draft-bpmn-edits`,
      { method: "POST" },
    );
  },

  applyBpmnEdit(
    engagementId: string,
    streamType: string,
    proposal: BpmnEditProposal,
  ): Promise<ProcessState> {
    return apiFetch<ProcessState>(
      `/api/v1/agents/${engagementId}/${streamType}/apply-bpmn-edit`,
      { method: "POST", body: JSON.stringify(proposal) },
    );
  },
};
