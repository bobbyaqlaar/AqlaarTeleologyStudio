import type { OrgTheme } from "@/lib/types";

export interface OrgThemeMeta {
  id: OrgTheme;
  label: string;
  shortLabel: string;
  description: string;
  /** Surface tint class (first token used by OrgThemeSection panels). */
  surfaceClass: string;
  badgeClass: string;
}

export const ORG_THEMES: OrgThemeMeta[] = [
  {
    id: "revenue",
    label: "Revenue",
    shortLabel: "Rev",
    description: "Top-line growth and monetization outcomes",
    surfaceClass: "bg-org-revenue-surface",
    badgeClass:
      "bg-org-revenue-surface text-org-revenue border-org-revenue",
  },
  {
    id: "cost",
    label: "Cost",
    shortLabel: "Cost",
    description: "Efficiency, margin, and operating expense",
    surfaceClass: "bg-org-cost-surface",
    badgeClass: "bg-org-cost-surface text-org-cost border-org-cost",
  },
  {
    id: "cx",
    label: "Customer experience",
    shortLabel: "CX",
    description: "Satisfaction, loyalty, and service quality",
    surfaceClass: "bg-org-cx-surface",
    badgeClass: "bg-org-cx-surface text-org-cx border-org-cx",
  },
  {
    id: "ttm",
    label: "Time to market",
    shortLabel: "TTM",
    description: "Speed of delivery and change velocity",
    surfaceClass: "bg-org-ttm-surface",
    badgeClass: "bg-org-ttm-surface text-org-ttm border-org-ttm",
  },
];

export const ORG_THEME_MAP = Object.fromEntries(
  ORG_THEMES.map((theme) => [theme.id, theme]),
) as Record<OrgTheme, OrgThemeMeta>;
