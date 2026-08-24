"use client";

import { useEffect, useState } from "react";
import { EngagementCard } from "@/components/engagements/engagement-card";
import { CreateEngagementDialog } from "@/components/engagements/create-engagement-dialog";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { BackendApiError } from "@/lib/api/backend";
import { useRole } from "@/lib/context/role-context";
import { engagementService } from "@/lib/services/engagement-service";
import type { Engagement } from "@/lib/types";

export function EngagementList(): React.ReactNode {
  const { signIn, session } = useRole();
  const [engagements, setEngagements] = useState<Engagement[]>([]);
  const [authRequired, setAuthRequired] = useState(false);
  const [loading, setLoading] = useState(true);
  const ssoRequired = process.env.NEXT_PUBLIC_OTS_AUTH_MODE === "required";

  useEffect(() => {
    let cancelled = false;

    const loadEngagements = async (): Promise<void> => {
      if (ssoRequired && !session) {
        setAuthRequired(true);
        setEngagements([]);
        setLoading(false);
        return;
      }

      setLoading(true);
      try {
        const data = await engagementService.list();
        if (cancelled) {
          return;
        }
        setAuthRequired(false);
        setEngagements(data);
      } catch (error: unknown) {
        if (cancelled) {
          return;
        }
        if (
          error instanceof BackendApiError &&
          (error.status === 401 || error.status === 403)
        ) {
          setAuthRequired(true);
          setEngagements([]);
        } else {
          setAuthRequired(false);
          setEngagements([]);
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    };

    void loadEngagements();

    return () => {
      cancelled = true;
    };
  }, [session, ssoRequired]);

  if (loading) {
    return (
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {Array.from({ length: 3 }).map((_, index) => (
          <Skeleton key={index} className="h-48 rounded-xl" />
        ))}
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-sm font-medium text-muted-foreground">
            {authRequired
              ? "Engagements"
              : `${engagements.length} engagement${engagements.length === 1 ? "" : "s"}`}
          </h2>
        </div>
        {authRequired ? null : (
          <CreateEngagementDialog
            onCreated={(engagement) =>
              setEngagements((current) => [engagement, ...current])
            }
          />
        )}
      </div>

      {authRequired ? (
        <div className="flex min-h-[40vh] items-center justify-center">
          <div className="w-full max-w-2xl space-y-3 rounded-xl border border-dashed border-border bg-card p-6 text-center">
            <p className="font-medium">Sign in to see engagements</p>
            <p className="text-sm text-muted-foreground">
              This workspace requires SSO.
            </p>
            <Button onClick={() => signIn()}>Sign in with SSO</Button>
          </div>
        </div>
      ) : engagements.length === 0 ? (
        <div className="rounded-xl border border-dashed border-border bg-card/40 p-10 text-center">
          <p className="text-sm font-medium">No engagements yet</p>
          <p className="mt-1 text-sm text-muted-foreground">
            Create your first engagement to load value stream baselines.
          </p>
        </div>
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
