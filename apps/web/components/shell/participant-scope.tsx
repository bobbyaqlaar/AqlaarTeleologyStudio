"use client";

import { useEffect } from "react";
import { demoActorId } from "@/lib/auth/session";
import { useRole } from "@/lib/context/role-context";
import { engagementService } from "@/lib/services/engagement-service";

/** Sets the role scope from this engagement's participant record. */
export function ParticipantScope({
  engagementId,
}: {
  engagementId: string;
}): null {
  const { setFunctionUnits, session } = useRole();

  useEffect(() => {
    let cancelled = false;
    const actorId = session?.sub ?? demoActorId();
    engagementService
      .get(engagementId)
      .then((engagement) => {
        if (cancelled || !engagement) {
          if (!cancelled) {
            setFunctionUnits([]);
          }
          return;
        }
        const mine = engagement.participants.find(
          (item) => item.userId === actorId,
        );
        setFunctionUnits(mine?.functionUnits ?? []);
      })
      .catch(() => {
        if (!cancelled) {
          setFunctionUnits([]);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [engagementId, session, setFunctionUnits]);

  return null;
}
