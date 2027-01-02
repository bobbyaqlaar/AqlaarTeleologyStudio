import type { OrgTheme } from "@/lib/types";

export interface OrgThemeMeta {
  id: OrgTheme;
  label: string;
  shortLabel: string;
  description: string;
  /** Surface tint class (first token used by OrgThemeSection panels). */
  surfaceClass: string;
  badgeClass: string;
  /** For the client itself, not for its customers. */
  internal: boolean;
}

/** Ids, labels and descriptions as in services/api/org_themes.py. */
export const ORG_THEMES: OrgThemeMeta[] = [
  {
    id: "revenue",
    label: "Revenue",
    shortLabel: "Rev",
    description: "Top-line growth and monetization outcomes",
    surfaceClass: "bg-org-revenue-surface",
    badgeClass:
      "bg-org-revenue-surface text-foreground border-org-revenue",
    internal: false,
  },
  {
    id: "cost",
    label: "Cost",
    shortLabel: "Cost",
    description: "Efficiency, margin, and operating expense",
    surfaceClass: "bg-org-cost-surface",
    badgeClass: "bg-org-cost-surface text-foreground border-org-cost",
    internal: false,
  },
  {
    id: "cx",
    label: "Customer experience",
    shortLabel: "CX",
    description: "Satisfaction, loyalty, and service quality",
    surfaceClass: "bg-org-cx-surface",
    badgeClass: "bg-org-cx-surface text-foreground border-org-cx",
    internal: false,
  },
  {
    id: "ttm",
    label: "Time to market",
    shortLabel: "TTM",
    description: "Speed of delivery and change velocity",
    surfaceClass: "bg-org-ttm-surface",
    badgeClass: "bg-org-ttm-surface text-foreground border-org-ttm",
    internal: false,
  },
  {
    id: "ix",
    label: "Internal - Experience",
    shortLabel: "Internal - Experience",
    description: "The client's own people and their systems, not their customers",
    surfaceClass: "bg-org-ix-surface",
    badgeClass: "bg-org-ix-surface text-foreground border-org-ix",
    internal: true,
  },
  {
    id: "risk",
    label: "Enterprise risk management",
    shortLabel: "Risk",
    description: "Security, compliance, continuity, and other risks to the business",
    surfaceClass: "bg-org-risk-surface",
    badgeClass: "bg-org-risk-surface text-foreground border-org-risk",
    internal: true,
  },
  {
    id: "brand",
    label: "Brand enhancement",
    shortLabel: "Brand",
    description: "Reputation, recognition, and trust in the market",
    surfaceClass: "bg-org-brand-surface",
    badgeClass: "bg-org-brand-surface text-foreground border-org-brand",
    internal: true,
  },
];

export const ORG_THEME_MAP = Object.fromEntries(
  ORG_THEMES.map((theme) => [theme.id, theme]),
) as Record<OrgTheme, OrgThemeMeta>;
