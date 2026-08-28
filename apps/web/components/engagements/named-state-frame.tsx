import { cn } from "@/lib/utils";

export type NamedStateTone = "auth" | "error" | "empty" | "loading";

const TONE_CARD: Record<NamedStateTone, string> = {
  auth: "border-dashed border-border bg-card",
  error: "border-border bg-card",
  empty: "border-dashed border-border bg-card/40",
  loading: "border-border bg-card",
};

interface NamedStateFrameProps {
  tone: NamedStateTone;
  title: string;
  description?: string;
  children?: React.ReactNode;
  nested?: boolean;
}

export function NamedStateFrame({
  tone,
  title,
  description,
  children,
  nested = false,
}: NamedStateFrameProps): React.ReactNode {
  const inline = tone === "empty" || nested;

  return (
    <div
      className={cn(
        "flex w-full items-center justify-center",
        inline ? undefined : "min-h-[40vh] px-6",
      )}
    >
      <div
        data-slot="named-state"
        data-tone={tone}
        className={cn(
          "w-full max-w-2xl space-y-4 rounded-xl border text-center",
          nested ? "p-4" : "p-10",
          TONE_CARD[tone],
        )}
      >
        <p
          className={cn(
            "font-heading text-xl font-medium",
            tone === "loading" && "animate-pulse text-muted-foreground",
          )}
        >
          {title}
        </p>
        {description ? (
          <p className="text-sm text-muted-foreground">{description}</p>
        ) : null}
        {children ? (
          <div className="flex justify-center pt-2">{children}</div>
        ) : null}
      </div>
    </div>
  );
}

