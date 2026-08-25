 "use client";

import { useEffect, useState } from "react";
import { AuthRequiredState } from "@/components/engagements/auth-required-state";
import { NamedStateFrame } from "@/components/engagements/named-state-frame";
import { EngagementCard } from "@/components/engagements/engagement-card";
import { CreateEngagementDialog } from "@/components/engagements/create-engagement-dialog";
import { LoadFailedState } from "@/components/engagements/load-failed-state";
import { Skeleton } from "@/components/ui/skeleton";
import { engagementListView, readLoadResult } from "@/lib/api/workspace-load";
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
  const [engagements, setEngagements] = useState<Engagement[]>([]);
  const [authRequired, setAuthRequired] = useState(false);
  const [loadError, setLoadError] = useState(false);
  const [loading, setLoading] = useState(true);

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
      setLoading(false);
    };

    void loadEngagements();

    return () => {
      cancelled = true;
    };
  }, []);

  const retryList = (): void => {
    setLoading(true);
    void readList().then((result) => {
      applyList(result);
      setLoading(false);
    });
  };

  if (loading) {
    return (
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {Array.from({ length: 3 }).map((_, index) => (
          <Skeleton key={index} className="h-48 rounded-xl" />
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
    return (
      <div className="space-y-6">
        <h2 className="text-sm font-medium text-muted-foreground">Engagements</h2>
        <AuthRequiredState />
      </div>
    );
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
        <CreateEngagementDialog
          onCreated={(engagement) =>
            setEngagements((current) => [engagement, ...current])
          }
        />
      </div>

      {view === "empty" ? (
        <NamedStateFrame
          tone="empty"
          title="No engagements yet"
          description="Create your first engagement to load value stream baselines."
        />
      ) : (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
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
