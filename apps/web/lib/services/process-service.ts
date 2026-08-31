import { apiFetch } from "@/lib/api/backend";
import { getTaskSummaries, saveProcessState } from "@/lib/mock/process-store";
import type {
  AiGapSuggestion,
  AiTagSuggestion,
  FunctionalUnit,
  ProcessComment,
  ProcessState,
  ValueStreamType,
} from "@/lib/types";

/** Postgres-backed via FastAPI. Reads and writes throw on failed HTTP
 * responses. Successful process bodies are mirrored into the local cache
 * so task lists and gap helpers see them. */
export const processService = {
  async load(
    engagementId: string,
    streamType: ValueStreamType,
    _industry?: string,
  ): Promise<ProcessState> {
    const state = await apiFetch<ProcessState>(
      `/api/v1/process/${engagementId}/${streamType}`,
    );
    return saveProcessState(state);
  },

  async saveXml(
    engagementId: string,
    streamType: ValueStreamType,
    bpmnXml: string,
  ): Promise<ProcessState> {
    const state = await apiFetch<ProcessState>(
      `/api/v1/process/${engagementId}/${streamType}`,
      { method: "PUT", body: JSON.stringify({ bpmnXml }) },
    );
    return saveProcessState(state);
  },

  async setFunctionUnit(
    engagementId: string,
    streamType: ValueStreamType,
    elementId: string,
    functionUnit: FunctionalUnit | undefined,
  ): Promise<ProcessState> {
    const state = await apiFetch<ProcessState>(
      `/api/v1/process/${engagementId}/${streamType}/elements/${elementId}`,
      {
        method: "PATCH",
        body: JSON.stringify({ functionUnit: functionUnit ?? null }),
      },
    );
    return saveProcessState(state);
  },

  async setSystems(
    engagementId: string,
    streamType: ValueStreamType,
    elementId: string,
    systems: string[],
  ): Promise<ProcessState> {
    const state = await apiFetch<ProcessState>(
      `/api/v1/process/${engagementId}/${streamType}/elements/${elementId}`,
      { method: "PATCH", body: JSON.stringify({ systems }) },
    );
    return saveProcessState(state);
  },

  async setLabel(
    engagementId: string,
    streamType: ValueStreamType,
    elementId: string,
    label: string | null,
  ): Promise<ProcessState> {
    const state = await apiFetch<ProcessState>(
      `/api/v1/process/${engagementId}/${streamType}/elements/${elementId}`,
      { method: "PATCH", body: JSON.stringify({ label }) },
    );
    return saveProcessState(state);
  },

  async applySuggestion(
    engagementId: string,
    streamType: ValueStreamType,
    elementId: string,
    suggestion: Pick<AiTagSuggestion, "functionUnit" | "systems">,
  ): Promise<ProcessState> {
    const state = await apiFetch<ProcessState>(
      `/api/v1/process/${engagementId}/${streamType}/elements/${elementId}`,
      {
        method: "PATCH",
        body: JSON.stringify({
          functionUnit: suggestion.functionUnit,
          systems: suggestion.systems,
          aiSuggestion: null,
        }),
      },
    );
    return saveProcessState(state);
  },

  async dismissSuggestion(
    engagementId: string,
    streamType: ValueStreamType,
    elementId: string,
  ): Promise<ProcessState> {
    const state = await apiFetch<ProcessState>(
      `/api/v1/process/${engagementId}/${streamType}/elements/${elementId}`,
      {
        method: "PATCH",
        body: JSON.stringify({ aiSuggestion: null }),
      },
    );
    return saveProcessState(state);
  },

  listTasks(engagementId: string, streamType: ValueStreamType) {
    return Promise.resolve(getTaskSummaries(engagementId, streamType));
  },
};

/** Postgres-backed via FastAPI. List and write throw on failed HTTP
 * responses so named load states and post errors can fire. */
export const commentService = {
  async list(
    engagementId: string,
    streamType: ValueStreamType,
    targetId?: string,
  ): Promise<ProcessComment[]> {
    const params = targetId ? `?targetId=${encodeURIComponent(targetId)}` : "";
    return apiFetch<ProcessComment[]>(
      `/api/v1/comments/${engagementId}/${streamType}${params}`,
    );
  },

  async listOpen(engagementId: string): Promise<ProcessComment[]> {
    return apiFetch<ProcessComment[]>(
      `/api/v1/comments/${engagementId}/open`,
    );
  },

  async add(
    input: Omit<ProcessComment, "id" | "createdAt">,
  ): Promise<ProcessComment> {
    return apiFetch<ProcessComment>("/api/v1/comments", {
      method: "POST",
      body: JSON.stringify(input),
    });
  },

  async resolve(commentId: string): Promise<ProcessComment | null> {
    return apiFetch<ProcessComment>(`/api/v1/comments/${commentId}/resolve`, {
      method: "POST",
    });
  },
};

async function analyzeGaps(
  engagementId: string,
  streamType: ValueStreamType,
): Promise<AiGapSuggestion[]> {
  const result = await apiFetch<{ suggestions: AiGapSuggestion[] }>(
    `/api/v1/gaps/${engagementId}/${streamType}/analyze`,
    { method: "POST" },
  );
  return result.suggestions;
}

/** Live gap analysis via the API. Throws on failed HTTP responses. */
export const aiGapService = {
  analyzeDebounced: (() => {
    const timers = new Map<string, ReturnType<typeof setTimeout>>();

    return (
      engagementId: string,
      streamType: ValueStreamType,
    ): Promise<AiGapSuggestion[]> => {
      const key = `${engagementId}:${streamType}`;

      return new Promise((resolve, reject) => {
        const existing = timers.get(key);
        if (existing) {
          clearTimeout(existing);
        }

        timers.set(
          key,
          setTimeout(() => {
            void analyzeGaps(engagementId, streamType).then(resolve, reject);
            timers.delete(key);
          }, 600),
        );
      });
    };
  })(),

  analyze(
    engagementId: string,
    streamType: ValueStreamType,
  ): Promise<AiGapSuggestion[]> {
    return analyzeGaps(engagementId, streamType);
  },
};
