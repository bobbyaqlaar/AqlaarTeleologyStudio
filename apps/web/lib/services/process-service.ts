import { apiFetch } from "@/lib/api/backend";
import { saveProcessState } from "@/lib/mock/process-store";
import { tasksFromStoredProcess } from "@/lib/process/stored-tasks";
import type {
  AiTagSuggestion,
  ApplicationTagChange,
  GapAnalysis,
  ProcessComment,
  ProcessState,
} from "@/lib/types";

/** Postgres-backed via FastAPI. Reads and writes throw on failed HTTP
 * responses. Successful writes are mirrored into the local cache. Task
 * lists are parsed from the stored BPMN, not from that cache. */
export const processService = {
  async load(
    engagementId: string,
    streamType: string,
    _industry?: string,
  ): Promise<ProcessState> {
    const state = await apiFetch<ProcessState>(
      `/api/v1/process/${engagementId}/${streamType}`,
    );
    return saveProcessState(state);
  },

  /** Plan S15 — F9. `expectedUpdatedAt` is the `updatedAt` this client last
   * received. Sent, the API answers 409 rather than overwriting a save that
   * landed in between; omitted, the write proceeds as it always did. */
  async saveXml(
    engagementId: string,
    streamType: string,
    bpmnXml: string,
    expectedUpdatedAt?: string,
  ): Promise<ProcessState> {
    const state = await apiFetch<ProcessState>(
      `/api/v1/process/${engagementId}/${streamType}`,
      {
        method: "PUT",
        body: JSON.stringify(
          expectedUpdatedAt === undefined
            ? { bpmnXml }
            : { bpmnXml, expectedUpdatedAt },
        ),
      },
    );
    return saveProcessState(state);
  },

  async setFunctionUnit(
    engagementId: string,
    streamType: string,
    elementId: string,
    functionUnit: string | undefined,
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

  async tagApplications(
    engagementId: string,
    streamType: string,
    elementId: string,
    change: ApplicationTagChange,
  ): Promise<ProcessState> {
    const state = await apiFetch<ProcessState>(
      `/api/v1/process/${engagementId}/${streamType}/elements/${elementId}`,
      { method: "PATCH", body: JSON.stringify(change) },
    );
    return saveProcessState(state);
  },

  async setLabel(
    engagementId: string,
    streamType: string,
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
    streamType: string,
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
    streamType: string,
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

  async listTasks(
    engagementId: string,
    streamType: string,
  ): Promise<ReturnType<typeof tasksFromStoredProcess>> {
    const state = await apiFetch<ProcessState>(
      `/api/v1/process/${engagementId}/${streamType}`,
    );
    return tasksFromStoredProcess(state);
  },
};

/** Postgres-backed via FastAPI. List and write throw on failed HTTP
 * responses so named load states and post errors can fire. */
export const commentService = {
  async list(
    engagementId: string,
    streamType: string,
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
  streamType: string,
): Promise<GapAnalysis> {
  // The whole reply: `source` says whether the model answered (PB-133).
  return apiFetch<GapAnalysis>(
    `/api/v1/gaps/${engagementId}/${streamType}/analyze`,
    { method: "POST" },
  );
}

/** Live gap analysis via the API. Throws on failed HTTP responses. */
export const aiGapService = {
  analyzeDebounced: (() => {
    const timers = new Map<string, ReturnType<typeof setTimeout>>();

    return (
      engagementId: string,
      streamType: string,
    ): Promise<GapAnalysis> => {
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
    streamType: string,
  ): Promise<GapAnalysis> {
    return analyzeGaps(engagementId, streamType);
  },
};
