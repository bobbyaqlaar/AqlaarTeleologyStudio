import { FUNCTION_PALETTE_TOKENS } from "@/lib/constants/function-units";
import {
  VALUE_STREAM_META,
  VALUE_STREAM_ORDER,
  parseValueStreamId,
} from "@/lib/constants/value-streams";
import type {
  Engagement,
  EnterpriseFunction,
  Industry,
  UpdateEngagementConfigInput,
  ValueStreamType,
} from "@/lib/types";

export interface MatrixProcessRow {
  familyType: ValueStreamType;
  label: string;
  enabled: boolean;
  selectedIndustry: Industry;
  origin: "native" | "copied";
}

export interface CustomProcessRow {
  type: string;
  label: string;
  enabled: true;
  origin: "custom";
}

export function slugifyIdentifier(raw: string): string {
  const base = raw
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 36);
  return base || "item";
}

/** Pin the customer vertical in Column 1; sort other verticals alphabetically. */
export function orderedVerticalColumns(
  customerVertical: Industry,
  availableVerticals: Industry[],
): Industry[] {
  const unique = Array.from(new Set([customerVertical, ...availableVerticals]));
  const others = unique
    .filter((vertical) => vertical !== customerVertical)
    .sort((a, b) => a.localeCompare(b));
  return [customerVertical, ...others];
}

/** Build initial Step 1 matrix rows + custom rows from persisted engagement state. */
export function buildInitialScopeRows(engagement: Engagement): {
  matrixRows: MatrixProcessRow[];
  customRows: CustomProcessRow[];
} {
  const cfgByType = new Map(
    (engagement.valueStreamConfig ?? []).map((item) => [item.type, item]),
  );
  const streamByType = new Map(
    engagement.valueStreams.map((item) => [item.type as string, item]),
  );

  const matrixRows: MatrixProcessRow[] = VALUE_STREAM_ORDER.map((familyType) => {
    const cfg = cfgByType.get(familyType);
    const stream = streamByType.get(familyType);
    const selectedIndustry =
      cfg?.sourceIndustry ?? stream?.sourceIndustry ?? engagement.industry;
    const origin: "native" | "copied" =
      selectedIndustry !== engagement.industry ? "copied" : "native";
    return {
      familyType,
      label: cfg?.label ?? stream?.label ?? VALUE_STREAM_META[familyType].label,
      enabled: cfg?.enabled ?? stream?.enabled ?? true,
      selectedIndustry,
      origin,
    };
  });

  const customRows: CustomProcessRow[] = [];
  const seenCustom = new Set<string>();
  for (const cfg of engagement.valueStreamConfig ?? []) {
    if (
      (cfg.origin === "custom" || !parseValueStreamId(cfg.type)) &&
      (cfg.enabled ?? true) &&
      !seenCustom.has(cfg.type)
    ) {
      seenCustom.add(cfg.type);
      customRows.push({
        type: cfg.type,
        label: cfg.label,
        enabled: true,
        origin: "custom",
      });
    }
  }

  return { matrixRows, customRows };
}

/** Enforce max 1 template per process family row across all verticals. */
export function selectMatrixCell(
  rows: MatrixProcessRow[],
  familyType: ValueStreamType,
  vertical: Industry,
  customerVertical: Industry,
): MatrixProcessRow[] {
  return rows.map((row) => {
    if (row.familyType !== familyType) {
      return row;
    }
    const origin: "native" | "copied" =
      vertical !== customerVertical ? "copied" : "native";
    return {
      ...row,
      enabled: true,
      selectedIndustry: vertical,
      origin,
    };
  });
}

export function activeProcessCount(
  matrixRows: MatrixProcessRow[],
  customRows: CustomProcessRow[],
): number {
  return (
    matrixRows.filter((row) => row.enabled).length + customRows.length
  );
}

/** Toggle a process family row on/off while guaranteeing >= 1 active process. */
export function toggleMatrixRowEnabled(
  rows: MatrixProcessRow[],
  customRows: CustomProcessRow[],
  familyType: ValueStreamType,
): MatrixProcessRow[] {
  const target = rows.find((row) => row.familyType === familyType);
  if (!target) {
    return rows;
  }
  if (target.enabled && activeProcessCount(rows, customRows) <= 1) {
    return rows;
  }
  return rows.map((row) =>
    row.familyType === familyType ? { ...row, enabled: !row.enabled } : row,
  );
}

/** Switch customer vertical and auto-load native templates for that vertical. */
export function switchCustomerVertical(
  rows: MatrixProcessRow[],
  nextVertical: Industry,
  mode: "replace-all" | "keep-copied",
): MatrixProcessRow[] {
  return rows.map((row) => {
    if (mode === "keep-copied" && row.origin === "copied") {
      const origin: "native" | "copied" =
        row.selectedIndustry === nextVertical ? "native" : "copied";
      return { ...row, origin };
    }
    return {
      ...row,
      enabled: true,
      selectedIndustry: nextVertical,
      origin: "native",
    };
  });
}

/** Explicit cross-vertical provenance badge text (null for native selections). */
export function copiedTemplateTag(
  row: MatrixProcessRow,
  customerVertical: Industry,
  formatVerticalLabel: (vertical: Industry) => string,
): string | null {
  if (!row.enabled || row.selectedIndustry === customerVertical) {
    return null;
  }
  return `Copied template · from ${formatVerticalLabel(row.selectedIndustry)}`;
}

/** Generate a unique custom process slug (`custom-<slug>`) for "+ Create from scratch". */
export function buildCustomProcessSlug(
  name: string,
  existingTypes: Iterable<string>,
): string {
  const existing = new Set(existingTypes);
  const base = `custom-${slugifyIdentifier(name)}`;
  if (!existing.has(base)) {
    return base;
  }
  let suffix = 2;
  while (existing.has(`${base}-${suffix}`)) {
    suffix += 1;
  }
  return `${base}-${suffix}`;
}

/** Create a blank custom process row — name only (NO lead/participating functions). */
export function createBlankCustomProcess(
  name: string,
  existingTypes: Iterable<string>,
): CustomProcessRow {
  const trimmed = name.trim();
  return {
    type: buildCustomProcessSlug(trimmed, existingTypes),
    label: trimmed,
    enabled: true,
    origin: "custom",
  };
}

/** Generate a unique custom enterprise function id (`custom-<slug>`). */
export function buildCustomFunctionId(
  label: string,
  existingIds: Iterable<string>,
): string {
  const existing = new Set(existingIds);
  const base = `custom-${slugifyIdentifier(label)}`;
  if (!existing.has(base)) {
    return base;
  }
  let suffix = 2;
  while (existing.has(`${base}-${suffix}`)) {
    suffix += 1;
  }
  return `${base}-${suffix}`;
}

/** Deterministically pick the next existing CSS palette token (`--fn-*`). */
export function nextPaletteToken(
  existingFunctions: EnterpriseFunction[],
): string {
  const counts = new Map<string, number>();
  for (const token of FUNCTION_PALETTE_TOKENS) {
    counts.set(token, 0);
  }
  for (const fn of existingFunctions) {
    if (counts.has(fn.token)) {
      counts.set(fn.token, (counts.get(fn.token) ?? 0) + 1);
    }
  }
  let best = FUNCTION_PALETTE_TOKENS[0] ?? "fn-operations";
  let bestCount = Number.POSITIVE_INFINITY;
  for (const token of FUNCTION_PALETTE_TOKENS) {
    const count = counts.get(token) ?? 0;
    if (count < bestCount) {
      best = token;
      bestCount = count;
    }
  }
  return best;
}

export function canDeleteFunction(
  fn: EnterpriseFunction,
  totalCount: number,
): { allowed: boolean; reason: string | null } {
  const usage = fn.usageCount ?? 0;
  if (usage > 0) {
    return {
      allowed: false,
      reason: `Referenced by ${usage} tagged item${usage === 1 ? "" : "s"}. Remove those references first.`,
    };
  }
  if (totalCount <= 1) {
    return {
      allowed: false,
      reason: "Keep at least one enterprise function in the directory.",
    };
  }
  return { allowed: true, reason: null };
}

export function buildStep1ConfigPayload(
  customerVertical: Industry,
  matrixRows: MatrixProcessRow[],
  customRows: CustomProcessRow[],
  functions: EnterpriseFunction[],
): UpdateEngagementConfigInput {
  return {
    industry: customerVertical,
    functionUnits: functions.map((fn) => fn.id),
    enterpriseFunctions: functions.map((fn) => ({
      id: fn.id,
      label: fn.label.trim(),
      standardId: fn.isCustom ? null : (fn.standardId ?? fn.id),
      isCustom: fn.isCustom,
      token: fn.token,
    })),
    valueStreams: [
      ...matrixRows.map((row) => ({
        type: row.familyType,
        label: row.label.trim(),
        enabled: row.enabled,
        origin: row.origin,
        sourceIndustry: row.selectedIndustry,
      })),
      ...customRows.map((row) => ({
        type: row.type,
        label: row.label.trim(),
        enabled: true,
        origin: "custom" as const,
        sourceIndustry: null,
      })),
    ],
    autoLoadTemplates: true,
  };
}
