import type { Engagement, ValueStreamType, WorkflowStep } from "@/lib/types";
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
  group: NavGroup;
}

/** First baseline-loaded stream in engagement order. Null if none loaded. */
export function firstLoadedStream(
  engagement: Engagement,
): ValueStreamType | null {
  return (
    engagement.valueStreams.find((stream) => stream.baselineLoaded)?.type ??
    null
  );
}

export function workflowStepHref(
  engagementId: string,
  step: WorkflowStep,
  loadedStream: string | null,
): string {
  switch (step) {
    case "streams":
      return `/engagements/${engagementId}/streams`;
    case "process":
      return loadedStream
        ? `/engagements/${engagementId}/streams/${loadedStream}/process`
        : `/engagements/${engagementId}/streams`;
    case "ontology":
      return loadedStream
        ? `/engagements/${engagementId}/streams/${loadedStream}/ontology`
        : `/engagements/${engagementId}/streams`;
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
    group: "journey",
  },
  {
    id: "streams",
    label: "Value streams",
    href: (id) => `/engagements/${id}/streams`,
    icon: GitBranch,
    step: "streams",
    group: "journey",
  },
  {
    id: "process",
    label: "Process",
    href: (id, stream) =>
      stream
        ? `/engagements/${id}/streams/${stream}/process`
        : `/engagements/${id}/streams`,
    icon: Network,
    step: "process",
    group: "journey",
  },
  {
    id: "ontology",
    label: "Ontology (OWL)",
    href: (id, stream) =>
      stream
        ? `/engagements/${id}/streams/${stream}/ontology`
        : `/engagements/${id}/streams`,
    icon: Network,
    step: "ontology",
    group: "journey",
  },
  {
    id: "teleology",
    label: "Teleology",
    href: (id) => `/engagements/${id}/teleology`,
    icon: Target,
    step: "teleology",
    group: "journey",
  },
  {
    id: "reality",
    label: "Reality ↔ Objectives",
    href: (id) => `/engagements/${id}/reality`,
    icon: Split,
    group: "more",
  },
  {
    id: "alignment",
    label: "Alignment",
    href: (id) => `/engagements/${id}/alignment`,
    icon: Gauge,
    group: "more",
  },
  {
    id: "initiatives",
    label: "Initiatives",
    href: (id) => `/engagements/${id}/initiatives`,
    icon: Rocket,
    group: "more",
  },
  {
    id: "workshop",
    label: "Workshop mode",
    href: (id) => `/engagements/${id}/workshop`,
    icon: Presentation,
    group: "more",
  },
  {
    id: "connectors",
    label: "Connectors",
    href: (id) => `/engagements/${id}/connectors`,
    icon: Cable,
    step: "connectors",
    group: "more",
  },
  {
    id: "review",
    label: "Review",
    href: (id) => `/engagements/${id}/review`,
    icon: ClipboardCheck,
    step: "review",
    group: "journey",
  },
  {
    id: "audit",
    label: "Audit trail",
    href: (id) => `/engagements/${id}/audit`,
    icon: History,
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
