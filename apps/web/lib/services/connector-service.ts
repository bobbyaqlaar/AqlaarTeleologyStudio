import { apiFetch, BackendApiError } from "@/lib/api/backend";
import { isAuthRequiredError } from "@/lib/api/auth-required-error";
import type {
  ApplyImportResult,
  ConnectorConnection,
  ConnectorType,
  FieldMapping,
  ImportPreviewResult,
  UpdateFieldMappingInput,
  ValueStreamType,
} from "@/lib/types";

/** Live Salesforce/Jira via FastAPI (Postgres-backed state, real HTTP
 * clients on the server). API-only — no in-memory mock fallback. */
export const connectorService = {
  async listConnections(engagementId: string): Promise<ConnectorConnection[]> {
    return apiFetch<ConnectorConnection[]>(
      `/api/v1/connectors/${engagementId}`,
    );
  },

  async listMappings(
    engagementId: string,
    connectorType?: ConnectorType,
    streamType?: ValueStreamType,
  ): Promise<FieldMapping[]> {
    const params = new URLSearchParams();
    if (connectorType) params.set("connectorType", connectorType);
    if (streamType) params.set("streamType", streamType);
    const suffix = params.size > 0 ? `?${params.toString()}` : "";
    return apiFetch<FieldMapping[]>(
      `/api/v1/connectors/${engagementId}/mappings${suffix}`,
    );
  },

  /** Validates credentials against the live system. Throws BackendApiError
   * with the server's reason (unconfigured / rejected). */
  async connect(
    engagementId: string,
    connectorType: ConnectorType,
    instanceUrl: string,
  ): Promise<ConnectorConnection | null> {
    return apiFetch<ConnectorConnection>(
      `/api/v1/connectors/${engagementId}/${connectorType}/connect`,
      { method: "POST", body: JSON.stringify({ instanceUrl }) },
    );
  },

  async disconnect(
    engagementId: string,
    connectorType: ConnectorType,
  ): Promise<ConnectorConnection | null> {
    return apiFetch<ConnectorConnection>(
      `/api/v1/connectors/${engagementId}/${connectorType}/disconnect`,
      { method: "POST" },
    );
  },

  async updateMapping(
    engagementId: string,
    mappingId: string,
    input: UpdateFieldMappingInput,
  ): Promise<FieldMapping | null> {
    return apiFetch<FieldMapping>(
      `/api/v1/connectors/${engagementId}/mappings/${mappingId}`,
      { method: "PATCH", body: JSON.stringify(input) },
    );
  },

  /** Live sample values per mapped source field. */
  async preview(
    engagementId: string,
    connectorType: ConnectorType,
    streamType: ValueStreamType,
  ): Promise<ImportPreviewResult> {
    try {
      return await apiFetch<ImportPreviewResult>(
        `/api/v1/connectors/${engagementId}/${connectorType}/preview`,
        { method: "POST", body: JSON.stringify({ streamType }) },
      );
    } catch (error) {
      if (isAuthRequiredError(error)) {
        throw error;
      }
      if (error instanceof BackendApiError) {
        return {
          connectorType,
          streamType,
          items: [],
          summary: { ready: 0, conflict: 0, unmapped: 0 },
          error: error.message,
        };
      }
      throw error;
    }
  },

  /**
   * `preview` is not sent: the API derives what it writes from the stored
   * mappings and its own sample, so a posted item would not be trusted. It is
   * still taken here to count what this screen was showing if the call fails.
   */
  async applyPreview(
    engagementId: string,
    connectorType: ConnectorType,
    streamType: ValueStreamType,
    preview: ImportPreviewResult,
  ): Promise<ApplyImportResult> {
    try {
      return await apiFetch<ApplyImportResult>(
        `/api/v1/connectors/${engagementId}/${connectorType}/apply`,
        { method: "POST", body: JSON.stringify({ streamType }) },
      );
    } catch (error) {
      if (isAuthRequiredError(error)) {
        throw error;
      }
      if (error instanceof BackendApiError) {
        return {
          applied: 0,
          skipped: preview.items.length,
          message: `Import failed — ${error.message}`,
        };
      }
      throw error;
    }
  },
};
