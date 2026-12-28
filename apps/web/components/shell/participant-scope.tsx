"use client";

import { useEffect } from "react";
import { usePathname } from "next/navigation";
import { BackendApiError } from "@/lib/api/backend";
import { ownRecord } from "@/lib/auth/engagement-role";
import { useRole } from "@/lib/context/role-context";
import { engagementService } from "@/lib/services/engagement-service";

/**
 * Sets the role and function units from this engagement's participant record.
 *
 * Someone else can change that record while this app is open. The API applies a
 * change to the next request; the screen reads it again on each page and when
 * the window regains focus (PB-139).
 */
export function ParticipantScope({
  engagementId,
}: {
  engagementId: string;
}): null {
  const { setParticipantRecord, userId } = useRole();
  const pathname = usePathname();

  // Another person, another engagement, or none: the old record is not theirs.
  useEffect(
    () => () => setParticipantRecord(null),
    [engagementId, userId, setParticipantRecord],
  );

  useEffect(() => {
    let latest = 0;
    const read = async (): Promise<void> => {
      const mine = ++latest;
      try {
        const engagement = await engagementService.get(engagementId);
        if (mine === latest) {
          setParticipantRecord(ownRecord(engagement?.participants, userId));
        }
      } catch (error: unknown) {
        // Only "not on this engagement" is an answer. Any other failure says
        // nothing about the record, so the last one read stays.
        const removed =
          error instanceof BackendApiError && error.status === 404;
        if (mine === latest && removed) {
          setParticipantRecord(null);
        }
      }
    };
    const onFocus = (): void => void read();
    void read();
    window.addEventListener("focus", onFocus);
    return () => {
      latest = -1;
      window.removeEventListener("focus", onFocus);
    };
  }, [engagementId, userId, pathname, setParticipantRecord]);

  return null;
}
