import type { BaselineTemplate, ValueStreamType } from "@/lib/types";

export const VALUE_STREAM_META: Record<
  ValueStreamType,
  { label: string; shortLabel: string; description: string }
> = {
  o2c: {
    label: "Order to Cash",
    shortLabel: "O2C",
    description: "Quote-to-order, fulfillment, billing, and collections.",
  },
  p2p: {
    label: "Procure to Pay",
    shortLabel: "P2P",
    description: "Requisition, sourcing, purchase orders, and supplier payment.",
  },
  c2m: {
    label: "Concept to Market",
    shortLabel: "C2M",
    description: "Ideation, development, launch, and product lifecycle.",
  },
  h2r: {
    label: "Hire to Retire",
    shortLabel: "H2R",
    description: "Recruiting, onboarding, development, and offboarding.",
  },
  t2r: {
    label: "Trouble to Resolve",
    shortLabel: "T2R",
    description: "Incident intake, diagnosis, resolution, and closure.",
  },
};

export const VALUE_STREAM_ORDER: ValueStreamType[] = [
  "o2c",
  "p2p",
  "c2m",
  "h2r",
  "t2r",
];

const STREAM_ID_SET = new Set<string>(VALUE_STREAM_ORDER);

/** Parse a URL/path segment into a known value stream, or null. */
export function parseValueStreamId(id: string): ValueStreamType | null {
  return STREAM_ID_SET.has(id) ? (id as ValueStreamType) : null;
}

/** Chip label for a canonical stream or a custom process id. */
export function streamShortLabel(id: string): string {
  const known = parseValueStreamId(id);
  if (known) {
    return VALUE_STREAM_META[known].shortLabel;
  }
  return id;
}

/**
 * Title for a `custom-*` slug: "custom-claims-intake" -> "Claims Intake".
 *
 * Lives here, beside the catalog, because two modules need it and a second
 * copy would be a second answer to "what is this stream called"
 * (`one-catalog`). `lib/process/current-flow-model.ts` imports it from here;
 * it already imports `VALUE_STREAM_META`, so the dependency runs this way
 * round and no cycle is created.
 */
export function titleFromCustomSlug(id: string): string {
  return id
    .replace(/^custom-/, "")
    .split(/[-_]+/)
    .filter(Boolean)
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(" ");
}

export type StreamMeta = (typeof VALUE_STREAM_META)[ValueStreamType];

/**
 * Meta for ANY stream id — canonical family or `custom-*` slug (PB-117).
 *
 * `VALUE_STREAM_META` is a Record over the five canonical families and
 * `ValueStream.type` is an open string, so `VALUE_STREAM_META[stream.type]`
 * is `undefined` for a custom stream and `.shortLabel` on it throws. That
 * crash took down the sign-off screen, and `tsc` had been reporting it as
 * TS7053 all along. Index through here instead: it always returns a meta, so
 * no caller has to remember to branch (`validate-on-the-receiving-side`).
 *
 * The label is a FALLBACK. Where the caller has the engagement's own
 * configured label for the stream, that one wins — this is what to show when
 * there is none, and it is never an empty string, because "" on screen reads
 * as "no name" rather than "named by the engagement".
 */
export function streamMetaFor(id: string): StreamMeta {
  const known = parseValueStreamId(id);
  if (known) {
    return VALUE_STREAM_META[known];
  }
  const title = titleFromCustomSlug(id) || id || "Custom process";
  return {
    label: title,
    shortLabel: title,
    description: "Custom process defined for this engagement.",
  };
}

export const BASELINE_TEMPLATES: BaselineTemplate[] = VALUE_STREAM_ORDER.map(
  (type) => ({
    id: `baseline-${type}`,
    streamType: type,
    name: VALUE_STREAM_META[type].label,
    description: VALUE_STREAM_META[type].description,
  }),
);
