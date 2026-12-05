import type { EnterpriseFunction, FunctionalUnit } from "@/lib/types";

export interface FunctionUnitMeta {
  id: FunctionalUnit;
  label: string;
  token: string;
  colorClass: string;
  dotClass: string;
}

const TOKEN_DOT_CLASS_MAP: Record<string, string> = {
  "fn-sales": "bg-fn-sales",
  "fn-marketing": "bg-fn-marketing",
  "fn-customer-care": "bg-fn-customer-care",
  "fn-finance": "bg-fn-finance",
  "fn-procurement": "bg-fn-procurement",
  "fn-production": "bg-fn-production",
  "fn-operations": "bg-fn-operations",
  "fn-hr": "bg-fn-hr",
  "fn-products": "bg-fn-products",
  "fn-it": "bg-fn-it",
  "fn-networks": "bg-fn-networks",
};

export const FUNCTION_PALETTE_TOKENS: string[] = Object.keys(TOKEN_DOT_CLASS_MAP);

export function dotClassForToken(token: string): string {
  return TOKEN_DOT_CLASS_MAP[token] ?? "bg-fn-operations";
}

export const FUNCTION_UNITS: FunctionUnitMeta[] = [
  {
    id: "sales",
    label: "Sales",
    token: "fn-sales",
    colorClass: "text-fn-sales",
    dotClass: "bg-fn-sales",
  },
  {
    id: "marketing",
    label: "Marketing",
    token: "fn-marketing",
    colorClass: "text-fn-marketing",
    dotClass: "bg-fn-marketing",
  },
  {
    id: "customer_care",
    label: "Customer care",
    token: "fn-customer-care",
    colorClass: "text-fn-customer-care",
    dotClass: "bg-fn-customer-care",
  },
  {
    id: "finance",
    label: "Finance",
    token: "fn-finance",
    colorClass: "text-fn-finance",
    dotClass: "bg-fn-finance",
  },
  {
    id: "procurement_scm",
    label: "Procurement / SCM",
    token: "fn-procurement",
    colorClass: "text-fn-procurement",
    dotClass: "bg-fn-procurement",
  },
  {
    id: "production",
    label: "Production",
    token: "fn-production",
    colorClass: "text-fn-production",
    dotClass: "bg-fn-production",
  },
  {
    id: "operations",
    label: "Operations",
    token: "fn-operations",
    colorClass: "text-fn-operations",
    dotClass: "bg-fn-operations",
  },
  {
    id: "hr",
    label: "Human Resources",
    token: "fn-hr",
    colorClass: "text-fn-hr",
    dotClass: "bg-fn-hr",
  },
  {
    id: "products",
    label: "Products",
    token: "fn-products",
    colorClass: "text-fn-products",
    dotClass: "bg-fn-products",
  },
  {
    id: "it",
    label: "IT",
    token: "fn-it",
    colorClass: "text-fn-it",
    dotClass: "bg-fn-it",
  },
  {
    id: "networks",
    label: "Networks",
    token: "fn-networks",
    colorClass: "text-fn-networks",
    dotClass: "bg-fn-networks",
  },
];

export const FUNCTION_UNIT_MAP = Object.fromEntries(
  FUNCTION_UNITS.map((unit) => [unit.id, unit]),
) as Record<FunctionalUnit, FunctionUnitMeta>;

/**
 * Meta for a function-unit id that came from DATA, not from the union (PB-117).
 *
 * `FUNCTION_UNIT_MAP` is keyed by `FunctionalUnit`, but rows carry an open
 * string, so `FUNCTION_UNIT_MAP[row.functionUnit]` is `undefined` for an id
 * the library does not know — reported by `tsc` as TS7053 at three call
 * sites. Null, not a fallback: every caller already writes
 * `row.functionUnit ? ... : null` and renders the null case. What none of them
 * handled was a present id that resolves to nothing.
 */
export function functionUnitMeta(id: string | null | undefined): FunctionUnitMeta | null {
  if (!id) {
    return null;
  }
  return FUNCTION_UNIT_MAP[id as FunctionalUnit] ?? null;
}

/**
 * The function units active for an engagement — the industry-appropriate subset
 * of the library declared by the engagement's profile. Falls back to the full
 * library when no config is present (mock/UI-only mode, or legacy engagements).
 * Order follows the engagement config when given, else the library order.
 */
export function functionUnitsFor(
  units?: FunctionalUnit[] | null,
): FunctionUnitMeta[] {
  if (!units || units.length === 0) {
    return FUNCTION_UNITS;
  }
  return units
    .map((id) => FUNCTION_UNIT_MAP[id])
    .filter((meta): meta is FunctionUnitMeta => Boolean(meta));
}

/**
 * Resolve an engagement's Enterprise Functions directory:
 * prefers API-backed `enterpriseFunctions` (with client renames & custom entries),
 * falling back to `functionUnits` or the full standard library.
 */
export function resolveEnterpriseFunctions(
  enterpriseFunctions?: EnterpriseFunction[] | null,
  functionUnits?: FunctionalUnit[] | null,
): EnterpriseFunction[] {
  if (enterpriseFunctions && enterpriseFunctions.length > 0) {
    return enterpriseFunctions;
  }
  return functionUnitsFor(functionUnits).map((unit) => ({
    id: unit.id,
    label: unit.label,
    standardId: unit.id,
    isCustom: false,
    token: unit.token,
    usageCount: 0,
  }));
}
