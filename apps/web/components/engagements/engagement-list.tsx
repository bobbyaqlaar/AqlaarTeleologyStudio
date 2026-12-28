"use client";

import { useEffect, useState } from "react";
import { AuthRequiredState } from "@/components/engagements/auth-required-state";
import { NamedStateFrame } from "@/components/engagements/named-state-frame";
import { EngagementCard } from "@/components/engagements/engagement-card";
import { CreateEngagementDialog } from "@/components/engagements/create-engagement-dialog";
import { LoadFailedState } from "@/components/engagements/load-failed-state";
import { Skeleton } from "@/components/ui/skeleton";
import { engagementListView, readLoadResult } from "@/lib/api/workspace-load";
import { useRole } from "@/lib/context/role-context";
import { engagementService } from "@/lib/services/engagement-service";
import type { Engagement } from "@/lib/types";

async function readList(): Promise<{
  authRequired: boolean;
  loadError: boolean;
  engagements: Engagement[];
}> {
  const result = await readLoadResult(() => engagementService.list());
  return {
    authRequired: result.authRequired,
    loadError: result.loadError,
    engagements: result.items,
  };
}

export function EngagementList(): React.ReactNode {
  const { canEdit, userId } = useRole();
  const [engagements, setEngagements] = useState<Engagement[]>([]);
  const [authRequired, setAuthRequired] = useState(false);
  const [loadError, setLoadError] = useState(false);
  // Whose list this is. Another person's is not shown while theirs loads.
  const [loadedFor, setLoadedFor] = useState<string | null>(null);
  const loading = loadedFor !== userId;

  const applyList = (result: {
    authRequired: boolean;
    loadError: boolean;
    engagements: Engagement[];
  }): void => {
    setAuthRequired(result.authRequired);
    setLoadError(result.loadError);
    setEngagements(result.engagements);
  };

  useEffect(() => {
    let cancelled = false;

    const loadEngagements = async (): Promise<void> => {
      const result = await readList();
      if (cancelled) {
        return;
      }
      applyList(result);
      setLoadedFor(userId);
    };

    void loadEngagements();

    return () => {
      cancelled = true;
    };
  }, [userId]);

  const retryList = (): void => {
    setLoadedFor(null);
    void readList().then((result) => {
      applyList(result);
      setLoadedFor(userId);
    });
  };

  if (loading) {
    return (
      <div className="flex flex-col gap-2">
        {Array.from({ length: 3 }).map((_, index) => (
          <Skeleton key={index} className="h-16 rounded-xl" />
        ))}
      </div>
    );
  }

  const view = engagementListView({
    authRequired,
    loadError,
    count: engagements.length,
  });

  if (view === "auth") {
    return <AuthRequiredState />;
  }

  if (view === "error") {
    return (
      <LoadFailedState
        title="Couldn't load engagements"
          onRetry={retryList}
      />
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-sm font-medium text-muted-foreground">
            {`${engagements.length} engagement${engagements.length === 1 ? "" : "s"}`}
          </h2>
        </div>
        {canEdit ? (
          <CreateEngagementDialog
            onCreated={(engagement) =>
              setEngagements((current) => [engagement, ...current])
            }
          />
        ) : null}
      </div>

      {view === "empty" ? (
        <NamedStateFrame
          tone="empty"
          title="No engagements yet"
          description={
            canEdit
              ? "Create your first engagement to load value stream baselines."
              : "Ask a consultant to add you to one. They can now find you by name."
          }
        />
      ) : (
        <div className="flex flex-col gap-2">
          {engagements.map((engagement) => (
            <EngagementCard
              key={engagement.id}
              engagement={engagement}
              onDeleted={(id) =>
                setEngagements((current) =>
                  current.filter((item) => item.id !== id),
                )
              }
            />
          ))}
        </div>
      )}
    </div>
  );
}
