import { AppHeader } from "@/components/shell/app-header";
import { WizardFooter } from "@/components/shell/wizard-footer";
import type { BreadcrumbItem } from "@/components/shell/app-breadcrumbs";
import type {
  EnterpriseFunction,
  FunctionalUnit,
  WorkflowStep,
} from "@/lib/types";

interface AppShellProps {
  children: React.ReactNode;
  breadcrumbs: BreadcrumbItem[];
  engagementId?: string;
  loadedStream?: string | null;
  currentStep?: WorkflowStep;
  enterpriseFunctions?: EnterpriseFunction[];
  functionUnits?: FunctionalUnit[];
  title?: string;
  actions?: React.ReactNode;
  /** Set true when a workspace renders its own interactive WizardFooter. */
  hideWizardFooter?: boolean;
}

export function AppShell({
  children,
  breadcrumbs,
  engagementId,
  loadedStream,
  currentStep,
  enterpriseFunctions,
  functionUnits,
  title,
  actions,
  hideWizardFooter = false,
}: AppShellProps): React.ReactNode {
  const showDefaultFooter =
    !hideWizardFooter && Boolean(engagementId) && Boolean(currentStep);

  return (
    <div className="flex h-dvh min-h-0 flex-col bg-background">
      <AppHeader
        breadcrumbs={breadcrumbs}
        engagementId={engagementId}
        loadedStream={loadedStream}
        currentStep={currentStep}
        enterpriseFunctions={enterpriseFunctions}
        functionUnits={functionUnits}
        title={title}
        actions={actions}
      />
      <main className="min-h-0 flex-1 overflow-auto p-4 lg:p-6">{children}</main>
      {showDefaultFooter && engagementId && currentStep ? (
        <WizardFooter
          engagementId={engagementId}
          currentStep={currentStep}
          loadedStream={loadedStream ?? null}
        />
      ) : null}
    </div>
  );
}
