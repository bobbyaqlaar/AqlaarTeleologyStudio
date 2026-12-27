import { useRouter } from "next/navigation";
import { useEffect, useEffectEvent } from "react";

/** The app page a click opens in this tab, or null if it leaves nothing. */
function pageOpenedBy(event: MouseEvent): string | null {
  const link =
    event.target instanceof Element
      ? event.target.closest<HTMLAnchorElement>("a[href]")
      : null;
  if (
    !link ||
    event.metaKey ||
    event.ctrlKey ||
    event.shiftKey ||
    event.altKey ||
    link.target === "_blank" ||
    link.hasAttribute("download") ||
    link.origin !== window.location.origin ||
    link.pathname === window.location.pathname
  ) {
    return null;
  }
  return link.pathname + link.search + link.hash;
}

/**
 * Keeps unsaved edits when the page is left (PB-149).
 * - A link to another page of the app: `saveThen` saves, then runs what it is
 *   given, which opens the page. If the save fails it must not run it.
 * - Back and Forward cannot be held: `save` runs as the page goes away.
 * - Reload, close, another site: the browser asks.
 */
export function useSaveOnLeave({
  unsaved,
  busy,
  saveThen,
  save,
}: {
  unsaved: boolean;
  /** A save is running already: nothing is sent again. */
  busy: boolean;
  saveThen: (open: () => void) => Promise<void>;
  save: () => Promise<unknown>;
}): void {
  const router = useRouter();

  const onClick = useEffectEvent((event: MouseEvent): void => {
    const href = pageOpenedBy(event);
    if (!href) {
      return;
    }
    event.preventDefault();
    if (!busy) {
      void saveThen(() => router.push(href));
    }
  });

  useEffect(() => {
    if (!unsaved) {
      return;
    }
    const click = (event: MouseEvent): void => onClick(event);
    const ask = (event: BeforeUnloadEvent): void => event.preventDefault();
    // Capture: before the link's own handler, which then does nothing.
    document.addEventListener("click", click, true);
    window.addEventListener("beforeunload", ask);
    return () => {
      document.removeEventListener("click", click, true);
      window.removeEventListener("beforeunload", ask);
    };
  }, [unsaved]);

  const onUnmount = useEffectEvent((): void => {
    if (unsaved && !busy) {
      // The page is gone: there is nowhere left to show a failure.
      save().catch(() => undefined);
    }
  });

  useEffect(() => () => onUnmount(), []);
}
