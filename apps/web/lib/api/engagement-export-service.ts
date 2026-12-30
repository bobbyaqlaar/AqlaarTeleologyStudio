import { apiDownload, triggerBrowserDownload } from "@/lib/api/backend";

export const engagementExportService = {
  async downloadPdf(
    engagementId: string,
    watermark = "CONFIDENTIAL - DRAFT",
  ): Promise<void> {
    const params = new URLSearchParams({ watermark });
    const blob = await apiDownload(
      `/api/v1/engagements/${engagementId}/export.pdf?${params}`,
    );
    triggerBrowserDownload(blob, `${engagementId}-export.pdf`);
  },

  /** Step 7's two files (PB-105). */
  async downloadHandoff(
    engagementId: string,
    file: "handoff.pdf" | "initiatives.csv",
  ): Promise<void> {
    const blob = await apiDownload(
      `/api/v1/engagements/${engagementId}/${file}`,
    );
    triggerBrowserDownload(blob, `${engagementId}-${file}`);
  },
};
