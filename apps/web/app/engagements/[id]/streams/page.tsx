import { notFound } from "next/navigation";
import { ScopeDirectoryWorkspace } from "@/components/scope/scope-directory-workspace";
import { AppShell } from "@/components/shell/app-shell";
import { firstLoadedStream } from "@/lib/constants/navigation";
import { engagementService } from "@/lib/services/engagement-service";

interface StreamsPageProps {
  params: Promise<{ id: string }>;
}

export default async function StreamsPage({
  params,
}: StreamsPageProps): Promise<React.ReactNode> {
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
        { label: "Scope & Enterprise Directory" },
      ]}
      engagementId={engagement.id}
      loadedStream={firstLoadedStream(engagement)}
      currentStep="scope"
      enterpriseFunctions={engagement.enterpriseFunctions}
      functionUnits={engagement.functionUnits}
      title="Step 1 · Scope & Enterprise Directory"
      hideWizardFooter
    >
      <ScopeDirectoryWorkspace engagement={engagement} />
    </AppShell>
  );
}
