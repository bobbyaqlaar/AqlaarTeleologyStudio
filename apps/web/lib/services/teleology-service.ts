import { apiFetch } from "@/lib/api/backend";
import type {
  ApprovalStatus,
  FunctionalUnit,
  TeleologyMatrix,
  TeleologyRow,
  UpdateTeleologyRowInput,
  ValueStreamType,
} from "@/lib/types";

async function setStatusApi(
  engagementId: string,
  rowId: string,
  status: ApprovalStatus,
): Promise<TeleologyRow | null> {
  return apiFetch<TeleologyRow>(
    `/api/v1/teleology/${engagementId}/rows/${rowId}/status`,
    { method: "POST", body: JSON.stringify({ approvalStatus: status }) },
  );
}

/** Postgres-backed via FastAPI. Reads and writes throw on failed HTTP
 * responses. */
export const teleologyService = {
  async getMatrix(engagementId: string): Promise<TeleologyMatrix> {
    return apiFetch<TeleologyMatrix>(`/api/v1/teleology/${engagementId}`);
  },

  async getRow(engagementId: string, rowId: string): Promise<TeleologyRow | null> {
    const matrix = await apiFetch<TeleologyMatrix>(
      `/api/v1/teleology/${engagementId}`,
    );
    return matrix.rows.find((row) => row.id === rowId) ?? null;
  },

  async updateRow(
    engagementId: string,
    rowId: string,
    input: UpdateTeleologyRowInput,
  ): Promise<TeleologyRow | null> {
    return apiFetch<TeleologyRow>(
      `/api/v1/teleology/${engagementId}/rows/${rowId}`,
      { method: "PATCH", body: JSON.stringify(input) },
    );
  },

  async addFunctionRow(
    engagementId: string,
    streamType: ValueStreamType,
    functionUnit: FunctionalUnit,
  ): Promise<TeleologyRow | null> {
    return apiFetch<TeleologyRow>(`/api/v1/teleology/${engagementId}/rows`, {
      method: "POST",
      body: JSON.stringify({ streamType, functionUnit }),
    });
  },

  submitForReview(
    engagementId: string,
    rowId: string,
  ): Promise<TeleologyRow | null> {
    return setStatusApi(engagementId, rowId, "in_review");
  },

  approveRow(
    engagementId: string,
    rowId: string,
  ): Promise<TeleologyRow | null> {
    return setStatusApi(engagementId, rowId, "approved");
  },

  rejectRow(
    engagementId: string,
    rowId: string,
  ): Promise<TeleologyRow | null> {
    return setStatusApi(engagementId, rowId, "rejected");
  },

  setStatus(
    engagementId: string,
    rowId: string,
    status: ApprovalStatus,
  ): Promise<TeleologyRow | null> {
    return setStatusApi(engagementId, rowId, status);
  },
};
