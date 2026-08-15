"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { buildAskPrompts } from "@/lib/ask/build-prompts";
import type {
  AskAnswer,
  AskMode,
  AskObjectiveInput,
  AskPrompt,
  AskStepInput,
} from "@/lib/ask/types";
import type { ValueStreamType } from "@/lib/types";

function storageKey(engagementId: string, streamType: ValueStreamType): string {
  return `ots-ask-skip:${engagementId}:${streamType}`;
}

export function useAskSession(input: {
  engagementId: string;
  streamType: ValueStreamType;
  steps: AskStepInput[];
  objectives?: AskObjectiveInput[];
  selectedStepId?: string | null;
  unlinkedToObjectives?: number;
  onAnswer: (prompt: AskPrompt, answer: AskAnswer) => Promise<void>;
  onPark: (prompt: AskPrompt, note: string) => Promise<void>;
}): {
  mode: AskMode;
  setMode: (mode: AskMode) => void;
  current: AskPrompt | null;
  queue: AskPrompt[];
  remaining: number;
  error: string | null;
  busy: boolean;
  skip: () => void;
  park: (note?: string) => Promise<void>;
  answer: (answer: AskAnswer) => Promise<void>;
  selectIndex: (index: number) => void;
} {
  const {
    engagementId,
    streamType,
    steps,
    objectives,
    selectedStepId,
    unlinkedToObjectives,
    onAnswer,
    onPark,
  } = input;

  const [mode, setMode] = useState<AskMode>("rail");
  const [skippedIds, setSkippedIds] = useState<string[]>([]);
  const [index, setIndex] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [answeredIds, setAnsweredIds] = useState<string[]>([]);

  useEffect(() => {
    try {
      const raw = sessionStorage.getItem(storageKey(engagementId, streamType));
      if (raw) {
        setSkippedIds(JSON.parse(raw) as string[]);
      } else {
        setSkippedIds([]);
      }
    } catch {
      setSkippedIds([]);
    }
    setAnsweredIds([]);
    setIndex(0);
    setError(null);
  }, [engagementId, streamType]);

  const baseQueue = useMemo(
    () =>
      buildAskPrompts({
        streamType,
        steps,
        objectives,
        selectedStepId,
        unlinkedToObjectives,
      }),
    [streamType, steps, objectives, selectedStepId, unlinkedToObjectives],
  );

  const queue = useMemo(() => {
    const open = baseQueue.filter((p) => !answeredIds.includes(p.id));
    const skipped = open.filter((p) => skippedIds.includes(p.id));
    const active = open.filter((p) => !skippedIds.includes(p.id));
    return [...active, ...skipped];
  }, [baseQueue, skippedIds, answeredIds]);

  const current = queue[index] ?? queue[0] ?? null;

  const persistSkipped = useCallback(
    (ids: string[]) => {
      setSkippedIds(ids);
      try {
        sessionStorage.setItem(
          storageKey(engagementId, streamType),
          JSON.stringify(ids),
        );
      } catch {
        // ignore quota
      }
    },
    [engagementId, streamType],
  );

  const skip = useCallback(() => {
    if (!current) {
      return;
    }
    const nextSkipped = skippedIds.includes(current.id)
      ? skippedIds
      : [...skippedIds, current.id];
    persistSkipped(nextSkipped);
    setIndex((i) => Math.min(i + 1, Math.max(queue.length - 1, 0)));
  }, [current, skippedIds, persistSkipped, queue.length]);

  const park = useCallback(
    async (note?: string) => {
      if (!current) {
        return;
      }
      setBusy(true);
      setError(null);
      try {
        await onPark(
          current,
          note?.trim() || `Parked: ${current.question}`,
        );
        setAnsweredIds((ids) => [...ids, current.id]);
        setIndex(0);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Could not park");
      } finally {
        setBusy(false);
      }
    },
    [current, onPark],
  );

  const answer = useCallback(
    async (payload: AskAnswer) => {
      if (!current) {
        return;
      }
      setBusy(true);
      setError(null);
      try {
        await onAnswer(current, payload);
        setAnsweredIds((ids) => [...ids, current.id]);
        persistSkipped(skippedIds.filter((id) => id !== current.id));
        setIndex(0);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Could not save answer");
      } finally {
        setBusy(false);
      }
    },
    [current, onAnswer, persistSkipped, skippedIds],
  );

  return {
    mode,
    setMode,
    current,
    queue,
    remaining: queue.length,
    error,
    busy,
    skip,
    park,
    answer,
    selectIndex: setIndex,
  };
}
