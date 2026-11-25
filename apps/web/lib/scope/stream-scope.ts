export function streamIsEnabled(stream: { enabled?: boolean | null }): boolean {
  return stream.enabled !== false;
}

export function baselineTally(
  streams: readonly { enabled?: boolean | null; baselineLoaded: boolean }[],
): { loaded: number; inScope: number } {
  const inScope = streams.filter(streamIsEnabled);
  return {
    loaded: inScope.filter((stream) => stream.baselineLoaded).length,
    inScope: inScope.length,
  };
}

export function firstEnabledLoadedStream(
  streams: readonly {
    type: string;
    enabled?: boolean | null;
    baselineLoaded: boolean;
  }[],
): string | null {
  return (
    streams.find((stream) => streamIsEnabled(stream) && stream.baselineLoaded)
      ?.type ?? null
  );
}
