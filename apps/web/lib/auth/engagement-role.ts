import type { Participant, UserRole } from "@/lib/types";

/** The API's rule, `membership.engagement_role`: on an engagement the lower of
 * the two roles applies (PB-139). The record never raises anyone. */
export function engagementRole(
  signedIn: UserRole,
  recorded: UserRole | null | undefined,
): UserRole {
  return signedIn === "consultant" && recorded === "stakeholder"
    ? "stakeholder"
    : signedIn;
}

export function ownRecord(
  participants: readonly Participant[] | undefined,
  userId: string,
): Participant | null {
  return participants?.find((person) => person.userId === userId) ?? null;
}
