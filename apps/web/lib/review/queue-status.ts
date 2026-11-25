import type { ReviewSummary } from "@/lib/types";

export type ReviewQueueStatus =
  | "draft"
  | "in_review"
  | "approved"
  | "rejected"
  | "open"
  | "accepted";

export function consultantAcceptedStatus(): "accepted" {
  return "accepted";
}

export function reviewStatusLabel(status: ReviewQueueStatus): string {
  if (status === "accepted") {
    return "Consultant accepted";
  }
  return status.replace("_", " ");
}

export function summariseReviewStatuses(
  statuses: readonly ReviewQueueStatus[],
): ReviewSummary {
  const summary: ReviewSummary = {
    inReview: 0,
    approved: 0,
    rejected: 0,
    openFeedback: 0,
    accepted: 0,
  };
  for (const status of statuses) {
    if (status === "open") {
      summary.openFeedback += 1;
    } else if (status === "in_review") {
      summary.inReview += 1;
    } else if (status === "approved") {
      summary.approved += 1;
    } else if (status === "rejected") {
      summary.rejected += 1;
    } else if (status === "accepted") {
      summary.accepted += 1;
    }
  }
  return summary;
}
