import Link from "next/link";
import { NamedStateFrame } from "@/components/engagements/named-state-frame";
import { buttonVariants } from "@/components/ui/button";
import { cn } from "@/lib/utils";

/** The API answered 403: it exists, and this visitor may not see it. */
export function EngagementDeniedState(): React.ReactNode {
  return (
    <NamedStateFrame
      tone="auth"
      title="You cannot see this"
      description="Your access does not include it. This is not a missing engagement and not a service outage."
    >
      <Link href="/engagements" className={cn(buttonVariants())}>
        Back to engagements
      </Link>
    </NamedStateFrame>
  );
}
