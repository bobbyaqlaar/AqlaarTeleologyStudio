import { AppShell } from "@/components/shell/app-shell";
import { EngagementList } from "@/components/engagements/engagement-list";
import { FunctionUnitLegend } from "@/components/functions/function-unit-legend";

export default function EngagementsPage(): React.ReactNode {
  return (
    <AppShell
      breadcrumbs={[{ label: "Engagements" }]}
      title="Engagements"
    >
      <div className="mx-auto max-w-7xl space-y-6">
        <p className="text-sm text-muted-foreground">
          Create, open, and manage client workspaces.
        </p>
        <EngagementList />
        <FunctionUnitLegend />
      </div>
    </AppShell>
  );
}
