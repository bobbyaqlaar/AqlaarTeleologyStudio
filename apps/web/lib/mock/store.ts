import {
  BASELINE_TEMPLATES,
  streamMetaFor,
  VALUE_STREAM_META,
} from "@/lib/constants/value-streams";
import { ensureProcessState } from "@/lib/mock/process-store";
import type {
  Engagement,
  UpdateEngagementConfigInput,
  ValueStreamType,
} from "@/lib/types";

function defaultValueStreamConfig(
  streams: Engagement["valueStreams"],
): NonNullable<Engagement["valueStreamConfig"]> {
  return streams.map((stream) => ({
    type: stream.type,
    label: stream.label ?? streamMetaFor(stream.type).label,
    enabled: stream.enabled ?? true,
  }));
}

const seedEngagements: Engagement[] = [
  {
    id: "eng-zenith-001",
    name: "Digital transformation — Phase 1",
    client: "Zenith Tech",
    status: "active",
    description:
      "Baseline mapping for five value streams with stakeholder workshops.",
    industry: "generic",
    participants: [
      {
        userId: "user-consultant-1",
        displayName: "Alex Morgan",
        role: "consultant",
      },
      {
        userId: "user-stakeholder-1",
        displayName: "Jordan Lee",
        role: "stakeholder",
        functionUnits: ["finance", "operations"],
      },
    ],
    valueStreams: BASELINE_TEMPLATES.map((baseline) => ({
      id: `stream-${baseline.streamType}-zenith`,
      type: baseline.streamType,
      label: VALUE_STREAM_META[baseline.streamType].label,
      enabled: true,
      baselineId: baseline.id,
      baselineLoaded: baseline.streamType === "o2c",
      approvalStatus: baseline.streamType === "o2c" ? "in_review" : "draft",
    })),
    functionUnits: ["sales", "finance", "operations"],
    valueStreamConfig: defaultValueStreamConfig(
      BASELINE_TEMPLATES.map((baseline) => ({
        id: `stream-${baseline.streamType}-zenith`,
        type: baseline.streamType,
        label: VALUE_STREAM_META[baseline.streamType].label,
        enabled: true,
        baselineId: baseline.id,
        baselineLoaded: baseline.streamType === "o2c",
        approvalStatus: baseline.streamType === "o2c" ? "in_review" : "draft",
      })),
    ),
    createdAt: "2026-05-01T09:00:00.000Z",
    updatedAt: "2026-06-08T14:30:00.000Z",
  },
  {
    id: "eng-globex-002",
    name: "Operating model refresh",
    client: "Globex Industries",
    status: "draft",
    description: "Initial scoping for O2C and P2P customization.",
    industry: "telecom",
    participants: [
      {
        userId: "user-consultant-1",
        displayName: "Alex Morgan",
        role: "consultant",
      },
    ],
    valueStreams: BASELINE_TEMPLATES.map((baseline) => ({
      id: `stream-${baseline.streamType}-globex`,
      type: baseline.streamType,
      label: VALUE_STREAM_META[baseline.streamType].label,
      enabled: true,
      baselineId: baseline.id,
      baselineLoaded: false,
      approvalStatus: "draft",
    })),
    functionUnits: ["finance", "operations"],
    valueStreamConfig: defaultValueStreamConfig(
      BASELINE_TEMPLATES.map((baseline) => ({
        id: `stream-${baseline.streamType}-globex`,
        type: baseline.streamType,
        label: VALUE_STREAM_META[baseline.streamType].label,
        enabled: true,
        baselineId: baseline.id,
        baselineLoaded: false,
        approvalStatus: "draft",
      })),
    ),
    createdAt: "2026-06-05T11:00:00.000Z",
    updatedAt: "2026-06-05T11:00:00.000Z",
  },
];

let engagements: Engagement[] = structuredClone(seedEngagements);

function createValueStreams(): Engagement["valueStreams"] {
  return BASELINE_TEMPLATES.map((baseline) => ({
    id: `stream-${baseline.streamType}-${crypto.randomUUID().slice(0, 8)}`,
    type: baseline.streamType,
    label: VALUE_STREAM_META[baseline.streamType].label,
    enabled: true,
    baselineId: baseline.id,
    baselineLoaded: false,
    approvalStatus: "draft",
  }));
}

export function getEngagementsSnapshot(): Engagement[] {
  return structuredClone(engagements);
}

export function getEngagementById(id: string): Engagement | undefined {
  const engagement = engagements.find((item) => item.id === id);
  return engagement ? structuredClone(engagement) : undefined;
}

export function addEngagement(
  input: Pick<Engagement, "name" | "client" | "description"> &
    Partial<Pick<Engagement, "industry">>,
): Engagement {
  const now = new Date().toISOString();
  const valueStreams = createValueStreams();
  const engagement: Engagement = {
    id: `eng-${crypto.randomUUID().slice(0, 8)}`,
    name: input.name,
    client: input.client,
    description: input.description,
    industry: input.industry ?? "generic",
    status: "draft",
    participants: [
      {
        userId: "user-consultant-1",
        displayName: "Alex Morgan",
        role: "consultant",
      },
    ],
    valueStreams,
    functionUnits: ["sales", "finance", "operations"],
    valueStreamConfig: defaultValueStreamConfig(valueStreams),
    createdAt: now,
    updatedAt: now,
  };

  engagements = [engagement, ...engagements];
  return structuredClone(engagement);
}

export function loadBaselineForStream(
  engagementId: string,
  streamType: ValueStreamType,
): Engagement | undefined {
  const index = engagements.findIndex((item) => item.id === engagementId);
  if (index === -1) {
    return undefined;
  }

  const engagement = engagements[index];
  const streamIndex = engagement.valueStreams.findIndex(
    (stream) => stream.type === streamType,
  );

  if (streamIndex === -1) {
    return undefined;
  }

  engagement.valueStreams[streamIndex].baselineLoaded = true;
  engagement.updatedAt = new Date().toISOString();
  engagements[index] = engagement;

  ensureProcessState(engagementId, streamType);

  return structuredClone(engagement);
}

export function updateStreamApprovalStatus(
  engagementId: string,
  streamType: ValueStreamType,
  approvalStatus: Engagement["valueStreams"][number]["approvalStatus"],
): Engagement | undefined {
  const index = engagements.findIndex((item) => item.id === engagementId);
  if (index === -1) {
    return undefined;
  }

  const engagement = engagements[index];
  const streamIndex = engagement.valueStreams.findIndex(
    (stream) => stream.type === streamType,
  );
  if (streamIndex === -1) {
    return undefined;
  }

  engagement.valueStreams[streamIndex].approvalStatus = approvalStatus;
  engagement.updatedAt = new Date().toISOString();
  engagements[index] = engagement;

  return structuredClone(engagement);
}

export function updateEngagementConfig(
  engagementId: string,
  input: UpdateEngagementConfigInput,
): Engagement | undefined {
  const index = engagements.findIndex((item) => item.id === engagementId);
  if (index === -1) {
    return undefined;
  }

  const engagement = engagements[index];
  const streamByType = new Map(
    engagement.valueStreams.map((stream) => [stream.type, stream]),
  );
  const nextValueStreams = input.valueStreams.map((streamConfig) => {
    const existing = streamByType.get(streamConfig.type as ValueStreamType);
    return {
      id:
        existing?.id ??
        `stream-${streamConfig.type}-${crypto.randomUUID().slice(0, 8)}`,
      type: streamConfig.type as ValueStreamType,
      label: streamConfig.label,
      enabled: streamConfig.enabled,
      baselineId: existing?.baselineId ?? `baseline-${streamConfig.type}`,
      baselineLoaded: existing?.baselineLoaded ?? false,
      approvalStatus: existing?.approvalStatus ?? "draft",
    };
  });

  engagement.functionUnits = [...input.functionUnits];
  engagement.valueStreamConfig = input.valueStreams.map((stream) => ({
    type: stream.type,
    label: stream.label,
    enabled: stream.enabled,
  }));
  engagement.valueStreams = nextValueStreams;
  engagement.updatedAt = new Date().toISOString();
  engagements[index] = engagement;

  return structuredClone(engagement);
}

export function removeEngagement(engagementId: string): boolean {
  const index = engagements.findIndex((item) => item.id === engagementId);
  if (index === -1) {
    return false;
  }
  engagements.splice(index, 1);
  return true;
}
