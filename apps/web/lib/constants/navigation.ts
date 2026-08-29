import type { WorkflowStep } from "@/lib/types";
import {
  Cable,
  ClipboardCheck,
  Gauge,
  GitBranch,
  History,
  LayoutDashboard,
  Network,
  Presentation,
  Rocket,
  Split,
  Target,
  type LucideIcon,
} from "lucide-react";

export type NavGroup = "journey" | "more";

export interface NavItem {
  id: string;
  label: string;
  href: (engagementId: string, loadedStream?: string) => string;
  icon: LucideIcon;
  step?: WorkflowStep;
  iteration: number;
  group: NavGroup;
}

/** Same rule as the stepper: first loaded baseline, else O2C. */
export function resolvedLoadedStream(
  firstLoadedStream: string | null,
): string {
  return firstLoadedStream ?? "o2c";
}

export function workflowStepHref(
  engagementId: string,
  step: WorkflowStep,
  firstLoadedStream: string | null,
): string {
  const stream = resolvedLoadedStream(firstLoadedStream);
  switch (step) {
    case "streams":
      return `/engagements/${engagementId}/streams`;
    case "process":
      return `/engagements/${engagementId}/streams/${stream}/process`;
    case "ontology":
      return `/engagements/${engagementId}/streams/${stream}/ontology`;
    case "teleology":
      return `/engagements/${engagementId}/teleology`;
    case "connectors":
      return `/engagements/${engagementId}/connectors`;
    case "review":
      return `/engagements/${engagementId}/review`;
  }
}

export const ENGAGEMENT_NAV: NavItem[] = [
  {
    id: "overview",
    label: "Overview",
    href: (id) => `/engagements/${id}`,
    icon: LayoutDashboard,
    iteration: 1,
    group: "journey",
  },
  {
    id: "streams",
    label: "Value streams",
    href: (id) => `/engagements/${id}/streams`,
    icon: GitBranch,
    step: "streams",
    iteration: 1,
    group: "journey",
  },
  {
    id: "process",
    label: "Process",
    href: (id, stream = resolvedLoadedStream(null)) =>
      `/engagements/${id}/streams/${stream}/process`,
    icon: Network,
    step: "process",
    iteration: 2,
    group: "journey",
  },
  {
    id: "ontology",
    label: "Ontology (OWL)",
    href: (id, stream = resolvedLoadedStream(null)) =>
      `/engagements/${id}/streams/${stream}/ontology`,
    icon: Network,
    step: "ontology",
    iteration: 3,
    group: "journey",
  },
  {
    id: "teleology",
    label: "Teleology",
    href: (id) => `/engagements/${id}/teleology`,
    icon: Target,
    step: "teleology",
    iteration: 4,
    group: "journey",
  },
  {
    id: "reality",
    label: "Reality ↔ Objectives",
    href: (id) => `/engagements/${id}/reality`,
    icon: Split,
    iteration: 6,
    group: "more",
  },
  {
    id: "alignment",
    label: "Alignment",
    href: (id) => `/engagements/${id}/alignment`,
    icon: Gauge,
    iteration: 6,
    group: "more",
  },
  {
    id: "initiatives",
    label: "Initiatives",
    href: (id) => `/engagements/${id}/initiatives`,
    icon: Rocket,
    iteration: 6,
    group: "more",
  },
  {
    id: "workshop",
    label: "Workshop mode",
    href: (id) => `/engagements/${id}/workshop`,
    icon: Presentation,
    iteration: 6,
    group: "more",
  },
  {
    id: "connectors",
    label: "Connectors",
    href: (id) => `/engagements/${id}/connectors`,
    icon: Cable,
    step: "connectors",
    iteration: 5,
    group: "more",
  },
  {
    id: "review",
    label: "Review",
    href: (id) => `/engagements/${id}/review`,
    icon: ClipboardCheck,
    step: "review",
    iteration: 5,
    group: "journey",
  },
  {
    id: "audit",
    label: "Audit trail",
    href: (id) => `/engagements/${id}/audit`,
    icon: History,
    iteration: 6,
    group: "more",
  },
];

export const WORKFLOW_STEPS: {
  step: WorkflowStep;
  label: string;
  number: number;
}[] = [
  { step: "streams", label: "Streams", number: 1 },
  { step: "process", label: "Process", number: 2 },
  { step: "ontology", label: "Ontology", number: 3 },
  { step: "teleology", label: "Teleology", number: 4 },
  { step: "review", label: "Review", number: 5 },
];

export const CURRENT_ITERATION = 6;
