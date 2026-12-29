import { apiFetch, BackendApiError } from "@/lib/api/backend";
import type {
  Industry,
  InitializeGraphResult,
  OntologyGraph,
  OwlClass,
  ShaclViolation,
  ThesaurusConcept,
  ThesaurusFramework,
  ValueStreamType,
} from "@/lib/types";

/** @deprecated Use BackendApiError — kept as alias for existing catch sites. */
export const OntologyApiError = BackendApiError;

export const ontologyService = {
  async health(): Promise<{ status: string; fuseki: boolean }> {
    return apiFetch("/health");
  },

  async listBaselines(): Promise<{
    industries: Record<string, ValueStreamType[]>;
    thesauri: string[];
  }> {
    return apiFetch("/api/v1/ontology/baselines");
  },

  async initialize(
    engagementId: string,
    streamType: string,
    industry: Industry = "generic",
  ): Promise<InitializeGraphResult> {
    return apiFetch(
      `/api/v1/ontology/${engagementId}/${streamType}/initialize?industry=${industry}`,
      { method: "POST" },
    );
  },

  async searchThesaurus(
    framework: ThesaurusFramework,
    query: string,
    limit = 25,
  ): Promise<ThesaurusConcept[]> {
    const params = new URLSearchParams({ q: query, limit: String(limit) });
    return apiFetch(`/api/v1/ontology/thesaurus/${framework}/search?${params}`);
  },

  async mapConcept(
    engagementId: string,
    streamType: string,
    classUri: string,
    conceptUri: string,
  ): Promise<OwlClass> {
    return apiFetch(
      `/api/v1/ontology/${engagementId}/${streamType}/concept-mapping`,
      { method: "POST", body: JSON.stringify({ classUri, conceptUri }) },
    );
  },

  async unmapConcept(
    engagementId: string,
    streamType: string,
    classUri: string,
    conceptUri: string,
  ): Promise<OwlClass> {
    return apiFetch(
      `/api/v1/ontology/${engagementId}/${streamType}/concept-mapping/remove`,
      { method: "POST", body: JSON.stringify({ classUri, conceptUri }) },
    );
  },

  async promoteSeed(
    engagementId: string,
    streamType: string,
    classUri: string,
    conceptUri: string,
  ): Promise<OwlClass> {
    return apiFetch(
      `/api/v1/ontology/${engagementId}/${streamType}/seeds/promote`,
      { method: "POST", body: JSON.stringify({ classUri, conceptUri }) },
    );
  },

  async demoteSeed(
    engagementId: string,
    streamType: string,
    classUri: string,
    conceptUri: string,
  ): Promise<OwlClass> {
    return apiFetch(
      `/api/v1/ontology/${engagementId}/${streamType}/seeds/demote`,
      { method: "POST", body: JSON.stringify({ classUri, conceptUri }) },
    );
  },

  async getGraph(
    engagementId: string,
    streamType: string,
  ): Promise<OntologyGraph> {
    return apiFetch(`/api/v1/ontology/${engagementId}/${streamType}`);
  },

  /** The server makes the URI and refuses a name the engagement already has. */
  async createClass(
    engagementId: string,
    streamType: string,
    fields: { label: string; functionUnit: string },
  ): Promise<OwlClass> {
    return apiFetch(`/api/v1/ontology/${engagementId}/${streamType}/classes`, {
      method: "POST",
      body: JSON.stringify(fields),
    });
  },

  async updateClass(
    engagementId: string,
    streamType: string,
    uri: string,
    updates: { label?: string; functionUnit?: string },
  ): Promise<OwlClass> {
    return apiFetch(`/api/v1/ontology/${engagementId}/${streamType}/classes`, {
      method: "PATCH",
      body: JSON.stringify({
        uri,
        label: updates.label,
        functionUnit: updates.functionUnit,
      }),
    });
  },

  /** Refused with 409 while anything links to the concept (PB-156). */
  async removeClass(
    engagementId: string,
    streamType: string,
    uri: string,
  ): Promise<void> {
    return apiFetch(
      `/api/v1/ontology/${engagementId}/${streamType}/classes/remove`,
      { method: "POST", body: JSON.stringify({ uri }) },
    );
  },

  async validateStream(
    engagementId: string,
    streamType: string,
  ): Promise<{ valid: boolean; violations: ShaclViolation[] }> {
    return apiFetch(`/api/v1/ontology/${engagementId}/${streamType}/validate`, {
      method: "POST",
    });
  },

  async linkBpmnElement(
    engagementId: string,
    streamType: string,
    classUri: string,
    bpmnElementId: string,
  ): Promise<OwlClass> {
    return apiFetch(`/api/v1/ontology/${engagementId}/${streamType}/links`, {
      method: "POST",
      body: JSON.stringify({ classUri, bpmnElementId }),
    });
  },

  async linkGoal(
    engagementId: string,
    streamType: string,
    classUri: string,
    teleologyRowId: string,
  ): Promise<OwlClass> {
    return apiFetch(
      `/api/v1/ontology/${engagementId}/${streamType}/goal-links`,
      {
        method: "POST",
        body: JSON.stringify({ classUri, teleologyRowId }),
      },
    );
  },

  async unlinkGoal(
    engagementId: string,
    streamType: string,
    classUri: string,
    teleologyRowId: string,
  ): Promise<OwlClass> {
    return apiFetch(
      `/api/v1/ontology/${engagementId}/${streamType}/goal-links/remove`,
      {
        method: "POST",
        body: JSON.stringify({ classUri, teleologyRowId }),
      },
    );
  },

  async unlinkBpmnElement(
    engagementId: string,
    streamType: string,
    classUri: string,
    bpmnElementId: string,
  ): Promise<OwlClass> {
    return apiFetch(
      `/api/v1/ontology/${engagementId}/${streamType}/links/unlink`,
      {
        method: "POST",
        body: JSON.stringify({ classUri, bpmnElementId }),
      },
    );
  },
};
