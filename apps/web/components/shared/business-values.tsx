import { useId } from "react";
import { ORG_THEMES, type OrgThemeMeta } from "@/lib/constants/org-themes";

interface BusinessValuesProps {
  /** Lays out the items of each group. */
  className?: string;
  children: (value: OrgThemeMeta) => React.ReactNode;
}

/** One item for each business value, the client's own three under "Internal". */
export function BusinessValues({
  className,
  children,
}: BusinessValuesProps): React.ReactNode {
  const heading = useId();
  return (
    <div className="space-y-4">
      <div className={className}>
        {ORG_THEMES.filter((value) => !value.internal).map(children)}
      </div>
      <div role="group" aria-labelledby={heading} className="space-y-2">
        <p id={heading} className="text-xs font-medium text-muted-foreground">
          Internal
        </p>
        <div className={className}>
          {ORG_THEMES.filter((value) => value.internal).map(children)}
        </div>
      </div>
    </div>
  );
}
