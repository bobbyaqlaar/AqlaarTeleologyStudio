import { notFound } from "next/navigation";
import { engagementService } from "@/lib/services/engagement-service";
import type { Engagement } from "@/lib/types";
import { engagementErrorKind } from "./engagement-error-kind";

/** Loads the engagement. A 404 is not found. Other failures still throw. */
export async function requireEngagement(id: string): Promise<Engagement> {
  let engagement: Engagement | null;
  try {
    engagement = await engagementService.get(id);
  } catch (error: unknown) {
    if (engagementErrorKind(error) === "missing") {
      notFound();
    }
    throw error;
  }
  if (!engagement) {
    notFound();
  }
  return engagement;
}
