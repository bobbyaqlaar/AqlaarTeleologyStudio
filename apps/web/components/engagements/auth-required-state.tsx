"use client";

import { Button } from "@/components/ui/button";
import { useRole } from "@/lib/context/role-context";

interface AuthRequiredStateProps {
  title?: string;
}

export function AuthRequiredState({
  title = "Sign in to see engagements",
}: AuthRequiredStateProps): React.ReactNode {
  const { signIn } = useRole();

  return (
    <div className="flex min-h-[40vh] items-center justify-center">
      <div className="w-full max-w-2xl space-y-3 rounded-xl border border-dashed border-border bg-card p-6 text-center">
        <p className="font-medium">{title}</p>
        <p className="text-sm text-muted-foreground">
          This workspace requires SSO.
        </p>
        <Button onClick={() => signIn()}>Sign in with SSO</Button>
      </div>
    </div>
  );
}
