import Link from "next/link";
import { notFound } from "next/navigation";
import { ArrowLeft } from "lucide-react";
import { SettingsGovernanceWorkspace } from "@/components/settings/settings-governance-workspace";
import { AppShell } from "@/components/shell/app-shell";
import { buttonVariants } from "@/components/ui/button";
import { firstLoadedStream } from "@/lib/constants/navigation";
import { engagementService } from "@/lib/services/engagement-service";
import { cn } from "@/lib/utils";

interface SettingsPageProps {
  params: Promise<{ id: string }>;
}

export default async function EngagementSettingsPage({
  params,
}: SettingsPageProps): Promise<React.ReactNode> {
  const { id } = await params;
  const engagement = await engagementService.get(id);

  if (!engagement) {
    notFound();
  }

  return (
    <AppShell
      breadcrumbs={[
        { label: "Engagements", href: "/engagements" },
        { label: engagement.client, href: `/engagements/${engagement.id}` },
        { label: "Settings & Governance" },
      ]}
      engagementId={engagement.id}
      loadedStream={firstLoadedStream(engagement)}
      enterpriseFunctions={engagement.enterpriseFunctions}
      functionUnits={engagement.functionUnits}
      title="Settings & Governance"
      actions={
        <Link
          href={`/engagements/${engagement.id}/streams`}
          className={cn(
            buttonVariants({ variant: "outline", size: "sm" }),
            "gap-2",
          )}
        >
          <ArrowLeft className="size-4" aria-hidden />
          Back to wizard
        </Link>
      }
    >
      <SettingsGovernanceWorkspace engagement={engagement} />
    </AppShell>
  );
}
