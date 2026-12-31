"use client";

import { AskAnswerControls } from "@/components/ask/ask-answer-controls";
import type { AskAnswer, AskMode, AskPrompt } from "@/lib/ask/types";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import type { InventoryView } from "@/lib/inventory/inventory";
import { cn } from "@/lib/utils";

export interface AskPanelProps {
  inventory: InventoryView;
  mode: AskMode;
  setMode: (mode: AskMode) => void;
  current: AskPrompt | null;
  queue: AskPrompt[];
  remaining: number;
  error: string | null;
  busy: boolean;
  onSkip: () => void;
  onPark: () => void;
  onAnswer: (answer: AskAnswer) => void;
  onSelectQueueItem?: (index: number) => void;
  className?: string;
}

/** Unified Ask chrome: rail (default), focus wizard, or discuss thread. */
export function AskPanel({
  inventory,
  mode,
  setMode,
  current,
  queue,
  remaining,
  error,
  busy,
  onSkip,
  onPark,
  onAnswer,
  onSelectQueueItem,
  className,
}: AskPanelProps): React.ReactNode {
  if (mode === "focus") {
    return (
      <div
        className={cn(
          "fixed inset-0 z-40 flex items-center justify-center bg-background/95 p-6",
          className,
        )}
      >
        <div className="w-full max-w-xl space-y-6 rounded-xl border border-border bg-card p-8 shadow-lg">
          <div className="flex items-center justify-between">
            <Badge variant="secondary">Focus · {remaining} left</Badge>
            <Button size="sm" variant="ghost" onClick={() => setMode("rail")}>
              Exit focus
            </Button>
          </div>
          {current ? (
            <>
              <div className="space-y-2">
                <p className="text-xs uppercase tracking-wide text-muted-foreground">
                  {current.artefactLabel}
                </p>
                <h2 className="text-2xl font-semibold leading-snug">
                  {current.question}
                </h2>
              </div>
              <AskAnswerControls
                prompt={current}
                inventory={inventory}
                busy={busy}
                onAnswer={onAnswer}
              />
              <div className="flex gap-2">
                <Button variant="outline" disabled={busy} onClick={onSkip}>
                  Skip
                </Button>
                <Button variant="secondary" disabled={busy} onClick={onPark}>
                  Park
                </Button>
              </div>
            </>
          ) : (
            <p className="text-muted-foreground">Queue clear. Exit focus.</p>
          )}
          {error ? (
            <p className="text-sm text-destructive" role="alert">
              {error}
            </p>
          ) : null}
        </div>
      </div>
    );
  }

  if (mode === "discuss") {
    return (
      <aside
        className={cn(
          "flex h-full min-h-[280px] w-full flex-col gap-3 rounded-lg border border-border bg-card p-4 lg:w-80",
          className,
        )}
      >
        <div className="flex items-center justify-between gap-2">
          <p className="text-sm font-medium">Discuss</p>
          <div className="flex gap-1">
            <Button size="sm" variant="ghost" onClick={() => setMode("rail")}>
              Rail
            </Button>
            <Button size="sm" variant="ghost" onClick={() => setMode("focus")}>
              Focus
            </Button>
          </div>
        </div>
        <div className="flex-1 space-y-3 overflow-auto">
          {current ? (
            <>
              <div className="rounded-lg bg-muted/40 px-3 py-2 text-sm">
                <p className="text-xs text-muted-foreground">Consultant</p>
                <p>{current.question}</p>
              </div>
              <AskAnswerControls
                prompt={current}
                inventory={inventory}
                busy={busy}
                onAnswer={onAnswer}
              />
            </>
          ) : (
            <p className="text-sm text-muted-foreground">No open asks.</p>
          )}
        </div>
        {error ? (
          <p className="text-sm text-destructive" role="alert">
            {error}
          </p>
        ) : null}
        <div className="flex gap-2">
          <Button size="sm" variant="outline" disabled={busy} onClick={onSkip}>
            Skip
          </Button>
          <Button size="sm" variant="secondary" disabled={busy} onClick={onPark}>
            Park
          </Button>
        </div>
      </aside>
    );
  }

  // Rail (default)
  return (
    <aside
      className={cn(
        "flex h-full min-h-[280px] w-full flex-col gap-3 rounded-lg border border-border bg-card p-4 lg:w-80",
        className,
      )}
      data-slot="ask-rail"
    >
      <div className="flex items-center justify-between gap-2">
        <div>
          <p className="text-sm font-medium">Ask</p>
          <p className="text-xs text-muted-foreground">
            {remaining} open · show-and-tell
          </p>
        </div>
        <div className="flex gap-1">
          <Button size="sm" variant="ghost" onClick={() => setMode("focus")}>
            Focus
          </Button>
          <Button size="sm" variant="ghost" onClick={() => setMode("discuss")}>
            Discuss
          </Button>
        </div>
      </div>

      {current ? (
        <div className="space-y-3">
          <div className="space-y-1">
            <Badge variant="outline" className="capitalize">
              {current.kind}
            </Badge>
            <p className="text-xs text-muted-foreground">
              {current.artefactLabel}
            </p>
            <p className="text-sm font-medium leading-snug">{current.question}</p>
          </div>
          <AskAnswerControls
            prompt={current}
            inventory={inventory}
            busy={busy}
            onAnswer={onAnswer}
          />
          <div className="flex gap-2">
            <Button size="sm" variant="outline" disabled={busy} onClick={onSkip}>
              Skip
            </Button>
            <Button
              size="sm"
              variant="secondary"
              disabled={busy}
              onClick={onPark}
            >
              Park
            </Button>
          </div>
        </div>
      ) : (
        <p className="text-sm text-muted-foreground">
          Queue clear for this stream.
        </p>
      )}

      {error ? (
        <p className="text-sm text-destructive" role="alert">
          {error}
        </p>
      ) : null}

      {queue.length > 1 ? (
        <div className="border-t border-border pt-3">
          <p className="mb-2 text-xs font-medium text-muted-foreground">
            Next asks
          </p>
          <ul className="max-h-28 space-y-1 overflow-auto text-xs">
            {queue.slice(0, 6).map((prompt, i) => (
              <li key={prompt.id}>
                <button
                  type="button"
                  className={cn(
                    "w-full truncate rounded px-1.5 py-1 text-left hover:bg-muted/50",
                    prompt.id === current?.id && "bg-muted/60 font-medium",
                  )}
                  onClick={() => onSelectQueueItem?.(i)}
                >
                  {prompt.question}
                </button>
              </li>
            ))}
          </ul>
        </div>
      ) : null}
    </aside>
  );
}
