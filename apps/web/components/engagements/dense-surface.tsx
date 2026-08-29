import { cn } from "@/lib/utils";

interface DenseSurfaceChromeProps {
  header: React.ReactNode;
  children: React.ReactNode;
  className?: string;
}

export function DenseSurfaceChrome({
  header,
  children,
  className,
}: DenseSurfaceChromeProps): React.ReactNode {
  return (
    <section data-slot="dense-surface" className={cn("flex flex-col gap-4", className)}>
      <div
        data-slot="dense-surface-header"
        className="rounded-xl border border-border bg-card px-5 py-4"
      >
        {header}
      </div>
      {children}
    </section>
  );
}
