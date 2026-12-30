import Link from "next/link";
import { Layers3, Presentation, Settings } from "lucide-react";
import { EngagementStepper } from "@/components/shell/engagement-stepper";
import { FunctionDirectoryPopover } from "@/components/shell/function-directory-popover";
import { RoleSwitcher } from "@/components/shell/role-switcher";
import { ThemeToggle } from "@/components/shell/theme-toggle";
import {
  AppBreadcrumbs,
  type BreadcrumbItem,
} from "@/components/shell/app-breadcrumbs";
import { buttonVariants } from "@/components/ui/button";
import type {
  EnterpriseFunction,
  FunctionalUnit,
  WorkflowStep,
} from "@/lib/types";
import { cn } from "@/lib/utils";

interface AppHeaderProps {
  breadcrumbs: BreadcrumbItem[];
  engagementId?: string;
  loadedStream?: string | null;
  currentStep?: WorkflowStep;
  enterpriseFunctions?: EnterpriseFunction[];
  functionUnits?: FunctionalUnit[];
  title?: string;
  actions?: React.ReactNode;
}

export function AppHeader({
  breadcrumbs,
  engagementId,
  loadedStream,
  currentStep,
  enterpriseFunctions,
  functionUnits,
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
      <div className="mx-auto flex max-w-7xl flex-col gap-3 px-4 py-3 lg:px-6">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <div className="flex min-w-0 items-center gap-3">
            <Link
              href="/engagements"
              data-slot="wordmark"
              aria-label="Ontology-Teleology Studio"
              className="flex shrink-0 items-center gap-2 transition-opacity duration-200 hover:opacity-80"
            >
              <span className="flex size-8 items-center justify-center rounded-lg bg-primary text-primary-foreground">
                <Layers3 className="size-4" aria-hidden />
              </span>
              <span className="hidden text-xs font-semibold tracking-wide text-foreground sm:inline">
                OTS
              </span>
            </Link>
            <div className="h-6 w-px shrink-0 bg-border" aria-hidden />
            <div className="min-w-0 space-y-0.5">
              {visibleCrumbs.length > 0 ? (
                <AppBreadcrumbs
                  items={visibleCrumbs}
                  currentHidden={crumbDuplicatesTitle}
                />
              ) : null}
              {title ? (
                <h1 className="truncate font-heading text-2xl font-medium tracking-tight">
                  {title}
                </h1>
              ) : null}
            </div>
          </div>

          <div className="flex shrink-0 flex-wrap items-center gap-2">
            {actions}
            <FunctionDirectoryPopover
              engagementId={engagementId}
              enterpriseFunctions={enterpriseFunctions}
              functionUnits={functionUnits}
            />
            {engagementId ? (
              <Link
                href={`/engagements/${engagementId}/workshop`}
                data-slot="present-link"
                aria-label="Present this engagement"
                title="Present this engagement"
                className={cn(
                  buttonVariants({ variant: "ghost", size: "sm" }),
                  "gap-1.5",
                )}
              >
                <Presentation className="size-4" aria-hidden />
                Present
              </Link>
            ) : null}
            {engagementId ? (
              <Link
                href={`/engagements/${engagementId}/settings`}
                data-slot="settings-governance-link"
                aria-label="Engagement settings and governance"
                title="Settings & Governance"
                className={cn(
                  buttonVariants({ variant: "ghost", size: "icon-sm" }),
                )}
              >
                <Settings className="size-4" aria-hidden />
              </Link>
            ) : null}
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
