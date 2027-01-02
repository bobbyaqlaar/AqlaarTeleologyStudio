import { StatusBanner } from "@/components/shared/status-banner";

/** Runs when the message appears, not when the page is drawn again. */
function show(box: HTMLDivElement | null): void {
  box?.scrollIntoView({ block: "nearest" });
}

/** Why a change was not made. It can be below the edge, so it is scrolled to. */
export function Refusal({
  reason,
}: {
  reason: string | null;
}): React.ReactNode {
  return reason ? (
    <div ref={show}>
      <StatusBanner variant="error" message={reason} />
    </div>
  ) : null;
}
