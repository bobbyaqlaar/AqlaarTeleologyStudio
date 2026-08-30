import { EngagementStepper } from "@/components/shell/engagement-stepper";
import { RoleSwitcher } from "@/components/shell/role-switcher";
import { ThemeToggle } from "@/components/shell/theme-toggle";
import { AppBreadcrumbs, type BreadcrumbItem } from "@/components/shell/app-breadcrumbs";
import type { ValueStreamType, WorkflowStep } from "@/lib/types";

interface AppHeaderProps {
  breadcrumbs: BreadcrumbItem[];
  engagementId?: string;
  loadedStream?: ValueStreamType | null;
  currentStep?: WorkflowStep;
  title?: string;
  actions?: React.ReactNode;
}

export function AppHeader({
  breadcrumbs,
  engagementId,
  loadedStream,
  currentStep,
  title,
  actions,
}: AppHeaderProps): React.ReactNode {
  const lastCrumb = breadcrumbs[breadcrumbs.length - 1];
  const crumbDuplicatesTitle =
    title !== undefined &&
    lastCrumb !== undefined &&
    lastCrumb.label === title;
  const visibleCrumbs = crumbDuplicatesTitle
    ? breadcrumbs.slice(0, -1)
    : breadcrumbs;

  return (
    <header className="border-b border-border bg-background/95 backdrop-blur supports-[backdrop-filter]:bg-background/80">
      <div className="flex flex-col gap-3 px-4 py-3 lg:px-6">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <div className="min-w-0 space-y-1">
            {visibleCrumbs.length > 0 ? (
              <AppBreadcrumbs items={visibleCrumbs} />
            ) : null}
            {title ? (
              <h1 className="truncate font-heading text-2xl font-medium tracking-tight">
                {title}
              </h1>
            ) : null}
          </div>
          <div className="flex shrink-0 items-center gap-2">
            {actions}
            <RoleSwitcher />
            <ThemeToggle />
          </div>
        </div>
        {engagementId && currentStep ? (
          <EngagementStepper
            engagementId={engagementId}
            currentStep={currentStep}
            loadedStream={loadedStream ?? null}
          />
        ) : null}
      </div>
    </header>
  );
}
