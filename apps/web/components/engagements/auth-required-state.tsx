"use client";

import { NamedStateFrame } from "@/components/engagements/named-state-frame";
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
    <NamedStateFrame
      tone="auth"
      title={title}
      description="This workspace requires SSO."
    >
      <Button onClick={() => signIn()}>Sign in with SSO</Button>
    </NamedStateFrame>
  );
}
