import {
  FUNCTION_UNIT_MAP,
  dotClassForToken,
  resolveEnterpriseFunctions,
} from "@/lib/constants/function-units";
import { industryLabel } from "@/lib/constants/industries";
import {
  VALUE_STREAM_META,
  parseValueStreamId,
} from "@/lib/constants/value-streams";
import type {
  EnterpriseFunction,
  FunctionalUnit,
  ProcessOrigin,
  ValueStream,
  ValueStreamConfig,
} from "@/lib/types";

export const CUSTOM_STREAM_ID_RE = /^custom-[a-z0-9][a-z0-9-]{1,47}$/;

export function isCustomStreamId(value: string): boolean {
  return CUSTOM_STREAM_ID_RE.test(value);
}

/** Accept either a canonical value stream id or a valid `custom-*` slug. */
export function parseProcessStreamId(value: string): string | null {
  const canonical = parseValueStreamId(value);
  if (canonical) {
    return canonical;
  }
  return isCustomStreamId(value) ? value : null;
}

export interface StreamDisplayInfo {
  id: string;
  label: string;
  shortLabel: string;
  origin: ProcessOrigin;
  sourceIndustry: string | null;
  provenanceLabel: string;
}

function titleFromCustomSlug(id: string): string {
  return id
    .replace(/^custom-/, "")
    .split(/[-_]+/)
    .filter(Boolean)
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(" ");
}

function shortLabelFor(id: string, label: string): string {
  const canonical = parseValueStreamId(id);
  if (canonical) {
    return VALUE_STREAM_META[canonical].shortLabel;
  }
  const trimmed = label.trim();
  if (trimmed.length <= 22) {
    return trimmed;
  }
  return `${trimmed.slice(0, 20)}…`;
}

/** Resolve display label, short chip label, and provenance for any stream. */
export function resolveStreamDisplay(
  streamId: string,
  engagementIndustry: string,
  valueStreams?: ValueStream[] | null,
  valueStreamConfig?: ValueStreamConfig[] | null,
): StreamDisplayInfo {
  const canonical = parseValueStreamId(streamId);
  const streamEntry = valueStreams?.find((item) => String(item.type) === streamId);
  const configEntry = valueStreamConfig?.find((item) => item.type === streamId);

  const origin: ProcessOrigin =
    streamEntry?.origin ??
    configEntry?.origin ??
    (isCustomStreamId(streamId) ? "custom" : "native");

  const sourceIndustry =
    streamEntry?.sourceIndustry ?? configEntry?.sourceIndustry ?? null;

  const fallbackLabel = canonical
    ? VALUE_STREAM_META[canonical].label
    : titleFromCustomSlug(streamId);

  const label =
    streamEntry?.label?.trim() ||
    configEntry?.label?.trim() ||
    fallbackLabel;

  let provenanceLabel: string;
  if (origin === "custom") {
    provenanceLabel = "Custom process · Created from scratch";
  } else if (origin === "copied" && sourceIndustry) {
    provenanceLabel = `Copied template · from ${industryLabel(sourceIndustry)}`;
  } else {
    provenanceLabel = `Native · ${industryLabel(engagementIndustry)}`;
  }

  return {
    id: streamId,
    label,
    shortLabel: shortLabelFor(streamId, label),
    origin,
    sourceIndustry,
    provenanceLabel,
  };
}

export interface ResolvedFunctionDisplay {
  id: string;
  label: string;
  standardLabel: string | null;
  token: string;
  dotClass: string;
  isCustom: boolean;
}

/** Resolve client-renamed or custom Enterprise Function display metadata. */
export function resolveFunctionDisplay(
  functionId: string | null | undefined,
  enterpriseFunctions?: EnterpriseFunction[] | null,
  fallbackUnits?: FunctionalUnit[] | null,
): ResolvedFunctionDisplay | null {
  if (!functionId) {
    return null;
  }
  const directory = resolveEnterpriseFunctions(enterpriseFunctions, fallbackUnits);
  const inDir = directory.find((item) => item.id === functionId);
  if (inDir) {
    const standardMeta =
      inDir.standardId && inDir.standardId in FUNCTION_UNIT_MAP
        ? FUNCTION_UNIT_MAP[inDir.standardId]
        : undefined;
    return {
      id: inDir.id,
      label: inDir.label,
      standardLabel:
        standardMeta && standardMeta.label !== inDir.label
          ? standardMeta.label
          : null,
      token: inDir.token,
      dotClass: dotClassForToken(inDir.token),
      isCustom: inDir.isCustom,
    };
  }

  if (functionId in FUNCTION_UNIT_MAP) {
    const std = FUNCTION_UNIT_MAP[functionId as FunctionalUnit];
    return {
      id: std.id,
      label: std.label,
      standardLabel: null,
      token: std.token,
      dotClass: std.dotClass,
      isCustom: false,
    };
  }

  return {
    id: functionId,
    label: titleFromCustomSlug(functionId),
    standardLabel: null,
    token: "fn-operations",
    dotClass: dotClassForToken("fn-operations"),
    isCustom: true,
  };
}

export interface ParticipatingFunctionSummary {
  fn: ResolvedFunctionDisplay;
  stepCount: number;
}

export interface ParticipatingFunctionsBreakdown {
  totalSteps: number;
  taggedSteps: number;
  untaggedSteps: number;
  participating: ParticipatingFunctionSummary[];
}

/**
 * Derive participating functions automatically from tagged steps.
 * Explicitly distinguishes empty (`totalSteps === 0`), untagged (`untaggedSteps`),
 * and participating functions ordered by step count descending then label.
 */
export function deriveParticipatingFunctions(
  items: Array<{ functionUnit?: string | null }>,
  enterpriseFunctions?: EnterpriseFunction[] | null,
  fallbackUnits?: FunctionalUnit[] | null,
): ParticipatingFunctionsBreakdown {
  const counts = new Map<string, number>();
  let taggedSteps = 0;
  let untaggedSteps = 0;

  for (const item of items) {
    const fnId = item.functionUnit?.trim();
    if (!fnId) {
      untaggedSteps += 1;
      continue;
    }
    taggedSteps += 1;
    counts.set(fnId, (counts.get(fnId) ?? 0) + 1);
  }

  const participating: ParticipatingFunctionSummary[] = [];
  for (const [fnId, stepCount] of counts.entries()) {
    const resolved = resolveFunctionDisplay(
      fnId,
      enterpriseFunctions,
      fallbackUnits,
    );
    if (resolved) {
      participating.push({ fn: resolved, stepCount });
    }
  }

  participating.sort((a, b) => {
    if (b.stepCount !== a.stepCount) {
      return b.stepCount - a.stepCount;
    }
    return a.fn.label.localeCompare(b.fn.label);
  });

  return {
    totalSteps: items.length,
    taggedSteps,
    untaggedSteps,
    participating,
  };
}
