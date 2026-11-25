export function feedbackScoreLabel(commentCount: number): string {
  return commentCount > 0 ? "Feedback resolved" : "No feedback filed";
}
