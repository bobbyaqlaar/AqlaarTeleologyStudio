import { forbidden, notFound, unauthorized } from "next/navigation";
import { engagementService } from "@/lib/services/engagement-service";
import type { Engagement } from "@/lib/types";
import { asServiceFailure, engagementErrorKind } from "./engagement-error-kind";

/**
 * Loads the engagement for a page, on the server.
 *
 * The failure is sorted HERE because this is the last place that has it: in
 * production Next.js hands the error boundary a redacted copy (PB-152). 401,
 * 403 and 404 go to their own files with their own HTTP status. An outage
 * reaches `error.tsx`, marked, with HTTP 500: a page cannot send 503.
 */
export async function requireEngagement(id: string): Promise<Engagement> {
  let engagement: Engagement | null;
  try {
    engagement = await engagementService.get(id);
  } catch (error: unknown) {
    switch (engagementErrorKind(error)) {
      case "auth":
        unauthorized();
      case "denied":
        forbidden();
      case "missing":
        notFound();
      case "failed":
        throw asServiceFailure(error);
      default:
        throw error;
    }
  }
  if (!engagement) {
    notFound();
  }
  return engagement;
}
