"use client";

import { useCallback, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import {
  ArchiveRestore,
  ArrowDown,
  ArrowUp,
  Loader2,
  Plus,
  Save,
  Settings2,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { StatusBanner } from "@/components/shared/status-banner";
import { engagementConfigService } from "@/lib/api/engagement-config-service";
import { FUNCTION_UNITS, FUNCTION_UNIT_MAP } from "@/lib/constants/function-units";
import {
  VALUE_STREAM_META,
  VALUE_STREAM_ORDER,
  parseValueStreamId,
} from "@/lib/constants/value-streams";
import { useRole } from "@/lib/context/role-context";
import type {
  Engagement,
  FunctionalUnit,
  UpdateEngagementConfigInput,
} from "@/lib/types";

interface EngagementConfigPanelProps {
  engagement: Engagement;
}

interface StreamDraft {
  type: string;
  label: string;
  enabled: boolean;
  baselineLoaded: boolean;
  shortLabel: string;
  description: string;
}

function buildFunctionUnits(engagement: Engagement): FunctionalUnit[] {
  return engagement.functionUnits?.length
    ? [...engagement.functionUnits]
    : FUNCTION_UNITS.map((unit) => unit.id);
}

function streamPresentation(type: string): {
  defaultLabel: string;
  shortLabel: string;
  description: string;
} {
  const knownType = parseValueStreamId(type);
  if (!knownType) {
    const fallback = type.trim() || "Custom stream";
    return {
      defaultLabel: fallback,
      shortLabel: fallback.toUpperCase(),
      description: "Configured value stream.",
    };
  }
  const meta = VALUE_STREAM_META[knownType];
  return {
    defaultLabel: meta.label,
    shortLabel: meta.shortLabel,
    description: meta.description,
  };
}

function buildStreamDrafts(engagement: Engagement): StreamDraft[] {
  const valueStreamsByType = new Map<string, Engagement["valueStreams"][number]>(
    engagement.valueStreams.map((stream) => [stream.type, stream]),
  );
  const configuredStreams =
    engagement.valueStreamConfig?.length && engagement.valueStreamConfig.length > 0
      ? engagement.valueStreamConfig
      : engagement.valueStreams.map((stream) => ({
          type: stream.type,
          label: stream.label ?? streamPresentation(stream.type).defaultLabel,
          enabled: stream.enabled ?? true,
        }));

  return configuredStreams.map((stream) => {
    const presentation = streamPresentation(stream.type);
    const row = valueStreamsByType.get(stream.type);
    return {
      type: stream.type,
      label:
        stream.label.trim() ||
        row?.label?.trim() ||
        presentation.defaultLabel,
      enabled: stream.enabled ?? row?.enabled ?? true,
      baselineLoaded: row?.baselineLoaded ?? false,
      shortLabel: presentation.shortLabel,
      description: presentation.description,
    };
  });
}

function snapshotForDraft(
  functionUnits: FunctionalUnit[],
  streams: StreamDraft[],
): string {
  return JSON.stringify({
    functionUnits,
    valueStreams: streams.map((stream) => ({
      type: stream.type,
      label: stream.label.trim(),
      enabled: stream.enabled,
    })),
  });
}

function setStreamEnabled(
  streams: StreamDraft[],
  streamType: string,
  enabled: boolean,
): StreamDraft[] {
  const index = streams.findIndex((stream) => stream.type === streamType);
  if (index === -1) {
    return streams;
  }

  const next = [...streams];
  const [stream] = next.splice(index, 1);
  const updated = { ...stream, enabled };

  if (enabled) {
    const firstArchivedIndex = next.findIndex((item) => !item.enabled);
    const insertAt = firstArchivedIndex === -1 ? next.length : firstArchivedIndex;
    next.splice(insertAt, 0, updated);
    return next;
  }

  next.push(updated);
  return next;
}

function moveEnabledStream(
  streams: StreamDraft[],
  streamType: string,
  direction: -1 | 1,
): StreamDraft[] {
  const enabledIndices = streams.reduce<number[]>((accumulator, stream, index) => {
    if (stream.enabled) {
      accumulator.push(index);
    }
    return accumulator;
  }, []);
  const currentPosition = enabledIndices.findIndex(
    (index) => streams[index]?.type === streamType,
  );
  const nextPosition = currentPosition + direction;

  if (
    currentPosition === -1 ||
    nextPosition < 0 ||
    nextPosition >= enabledIndices.length
  ) {
    return streams;
  }

  const currentIndex = enabledIndices[currentPosition];
  const swapIndex = enabledIndices[nextPosition];
  const next = [...streams];
  [next[currentIndex], next[swapIndex]] = [next[swapIndex], next[currentIndex]];
  return next;
}

function insertActiveStream(
  streams: StreamDraft[],
  stream: StreamDraft,
): StreamDraft[] {
  const next = [...streams];
  const firstArchivedIndex = next.findIndex((item) => !item.enabled);
  const insertAt = firstArchivedIndex === -1 ? next.length : firstArchivedIndex;
  next.splice(insertAt, 0, stream);
  return next;
}

function moveFunctionUnit(
  units: FunctionalUnit[],
  unit: FunctionalUnit,
  direction: -1 | 1,
): FunctionalUnit[] {
  const currentIndex = units.indexOf(unit);
  const nextIndex = currentIndex + direction;

  if (currentIndex === -1 || nextIndex < 0 || nextIndex >= units.length) {
    return units;
  }

  const next = [...units];
  [next[currentIndex], next[nextIndex]] = [next[nextIndex], next[currentIndex]];
  return next;
}

function streamLabelInputId(streamType: string): string {
  const safeType = streamType
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "");
  return `stream-label-${safeType || "custom"}`;
}

export function EngagementConfigPanel({
  engagement,
}: EngagementConfigPanelProps): React.ReactNode {
  const router = useRouter();
  const { canEditAll } = useRole();
  const [functionUnits, setFunctionUnits] = useState<FunctionalUnit[]>(() =>
    buildFunctionUnits(engagement),
  );
  const [streams, setStreams] = useState<StreamDraft[]>(() =>
    buildStreamDrafts(engagement),
  );
  const [saving, setSaving] = useState(false);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [initialSnapshot, setInitialSnapshot] = useState<string>(() =>
    snapshotForDraft(buildFunctionUnits(engagement), buildStreamDrafts(engagement)),
  );

  const activeStreams = useMemo(
    () => streams.filter((stream) => stream.enabled),
    [streams],
  );
  const archivedStreams = useMemo(
    () => streams.filter((stream) => !stream.enabled),
    [streams],
  );
  const availableStreamTypes = useMemo(
    () =>
      VALUE_STREAM_ORDER.filter(
        (type) => !streams.some((stream) => stream.type === type),
      ),
    [streams],
  );
  const dirty = useMemo(
    () => snapshotForDraft(functionUnits, streams) !== initialSnapshot,
    [functionUnits, initialSnapshot, streams],
  );
  const invalidLabel = useMemo(
    () => streams.find((stream) => stream.label.trim().length === 0) ?? null,
    [streams],
  );

  const toggleUnit = useCallback((unit: FunctionalUnit, checked: boolean): void => {
    setFunctionUnits((current) => {
      if (checked) {
        return current.includes(unit) ? current : [...current, unit];
      }
      return current.filter((item) => item !== unit);
    });
  }, []);

  const updateStream = useCallback(
    (streamType: string, updater: (stream: StreamDraft) => StreamDraft): void => {
      setStreams((current) =>
        current.map((stream) =>
          stream.type === streamType ? updater(stream) : stream,
        ),
      );
    },
    [],
  );

  const handleStreamEnabledChange = useCallback(
    (stream: StreamDraft, enabled: boolean): void => {
      if (!enabled && stream.baselineLoaded) {
        const confirmed = window.confirm(
          `${stream.label} already has loaded baseline data. Archive stream anyway? Existing artefacts stay in place until re-enabled.`,
        );
        if (!confirmed) {
          return;
        }
      }

      setStreams((current) => setStreamEnabled(current, stream.type, enabled));
    },
    [],
  );

  const handleSave = async (): Promise<void> => {
    const normalizedStreams = streams.map((stream) => ({
      type: stream.type,
      label: stream.label.trim(),
      enabled: stream.enabled,
    }));
    if (functionUnits.length < 1) {
      setStatusMessage("Select at least one function unit.");
      return;
    }
    if (normalizedStreams.some((stream) => stream.label.length === 0)) {
      setStatusMessage("Each stream needs a label.");
      return;
    }
    if (!normalizedStreams.some((stream) => stream.enabled)) {
      setStatusMessage("Keep at least one stream enabled.");
      return;
    }

    const payload: UpdateEngagementConfigInput = {
      functionUnits,
      valueStreams: normalizedStreams,
    };

    setSaving(true);
    setStatusMessage(null);
    try {
      const updated = await engagementConfigService.update(engagement.id, payload);
      if (!updated) {
        setStatusMessage("Engagement not found.");
        return;
      }
      const nextFunctionUnits = buildFunctionUnits(updated);
      const nextStreams = buildStreamDrafts(updated);
      setFunctionUnits(nextFunctionUnits);
      setStreams(nextStreams);
      setInitialSnapshot(snapshotForDraft(nextFunctionUnits, nextStreams));
      setStatusMessage("Config saved.");
      router.refresh();
    } catch (error) {
      setStatusMessage(
        error instanceof Error ? error.message : "Could not save config.",
      );
    } finally {
      setSaving(false);
    }
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2 text-base">
          <Settings2 className="size-4 text-primary" />
          Engagement config
        </CardTitle>
        <CardDescription>
          Choose function-unit scope and active value streams for this engagement.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-6">
        <section className="space-y-3">
          <div>
            <p className="text-sm font-medium">Function units</p>
            <p className="text-xs text-muted-foreground">
              Full library shown. Keep at least one checked. Saved order follows
              selected list below.
            </p>
          </div>
          <div className="grid gap-2 sm:grid-cols-2">
            {FUNCTION_UNITS.map((unit) => {
              const checked = functionUnits.includes(unit.id);
              return (
                <label
                  key={unit.id}
                  className="flex items-center gap-3 rounded-lg border border-border bg-muted/15 px-3 py-2 text-sm"
                >
                  <input
                    type="checkbox"
                    className="size-4 accent-primary"
                    checked={checked}
                    disabled={!canEditAll || saving}
                    onChange={(event) => toggleUnit(unit.id, event.target.checked)}
                  />
                  <span>{FUNCTION_UNIT_MAP[unit.id].label}</span>
                </label>
              );
            })}
          </div>
          <div className="space-y-2 rounded-lg border border-border bg-muted/10 p-3">
            <div>
              <p className="text-sm font-medium">Selected order</p>
              <p className="text-xs text-muted-foreground">
                Reorder checked units before saving.
              </p>
            </div>
            {functionUnits.length > 0 ? (
              <div className="space-y-2">
                {functionUnits.map((unit, index) => (
                  <div
                    key={unit}
                    className="flex items-center justify-between gap-3 rounded-md border border-border bg-background px-3 py-2 text-sm"
                  >
                    <span>{FUNCTION_UNIT_MAP[unit].label}</span>
                    <div className="flex items-center gap-2">
                      <Button
                        type="button"
                        variant="outline"
                        size="icon-sm"
                        aria-label={`Move ${FUNCTION_UNIT_MAP[unit].label} up`}
                        disabled={!canEditAll || saving || index === 0}
                        onClick={() =>
                          setFunctionUnits((current) =>
                            moveFunctionUnit(current, unit, -1),
                          )
                        }
                      >
                        <ArrowUp className="size-4" />
                      </Button>
                      <Button
                        type="button"
                        variant="outline"
                        size="icon-sm"
                        aria-label={`Move ${FUNCTION_UNIT_MAP[unit].label} down`}
                        disabled={
                          !canEditAll ||
                          saving ||
                          index === functionUnits.length - 1
                        }
                        onClick={() =>
                          setFunctionUnits((current) =>
                            moveFunctionUnit(current, unit, 1),
                          )
                        }
                      >
                        <ArrowDown className="size-4" />
                      </Button>
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-xs text-muted-foreground">
                Select at least one unit.
              </p>
            )}
          </div>
        </section>

        <section className="space-y-3">
          <div>
            <p className="text-sm font-medium">Active streams</p>
            <p className="text-xs text-muted-foreground">
              Rename, reorder, or archive streams. Loaded streams keep existing data.
            </p>
          </div>
          <div className="space-y-3">
            {activeStreams.map((stream, index) => (
              <article
                key={stream.type}
                className="rounded-lg border border-border bg-muted/15 p-4"
              >
                <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                  <div>
                    <p className="text-sm font-semibold">{stream.shortLabel}</p>
                    <p className="text-xs text-muted-foreground">
                      {stream.description}
                    </p>
                  </div>
                  <div className="space-y-1 text-right">
                    <label className="flex items-center justify-end gap-2 text-xs text-muted-foreground">
                      <input
                        type="checkbox"
                        className="size-4 accent-primary"
                        checked={stream.enabled}
                        disabled={!canEditAll || saving}
                        onChange={(event) =>
                          handleStreamEnabledChange(stream, event.target.checked)
                        }
                      />
                      Enabled
                    </label>
                    {stream.baselineLoaded ? (
                      <p className="text-[11px] text-status-warning-foreground">
                        Disable keeps loaded artefacts.
                      </p>
                    ) : (
                      <p className="text-[11px] text-muted-foreground">
                        Disable hides stream until re-enabled.
                      </p>
                    )}
                  </div>
                </div>

                <div className="mt-4 grid gap-3 md:grid-cols-[minmax(0,1fr)_auto]">
                  <div className="space-y-1.5">
                    <label
                      htmlFor={streamLabelInputId(stream.type)}
                      className="text-xs font-medium text-muted-foreground"
                    >
                      Label
                    </label>
                    <Input
                      id={streamLabelInputId(stream.type)}
                      value={stream.label}
                      disabled={!canEditAll || saving}
                      onChange={(event) =>
                        updateStream(stream.type, (current) => ({
                          ...current,
                          label: event.target.value,
                        }))
                      }
                    />
                  </div>

                  <div className="flex items-end gap-2">
                    <Button
                      type="button"
                      variant="outline"
                      size="icon-sm"
                      aria-label={`Move ${stream.label} up`}
                      disabled={!canEditAll || saving || index === 0}
                      onClick={() =>
                        setStreams((current) =>
                          moveEnabledStream(current, stream.type, -1),
                        )
                      }
                    >
                      <ArrowUp className="size-4" />
                    </Button>
                    <Button
                      type="button"
                      variant="outline"
                      size="icon-sm"
                      aria-label={`Move ${stream.label} down`}
                      disabled={
                        !canEditAll ||
                        saving ||
                        index === activeStreams.length - 1
                      }
                      onClick={() =>
                        setStreams((current) =>
                          moveEnabledStream(current, stream.type, 1),
                        )
                      }
                    >
                      <ArrowDown className="size-4" />
                    </Button>
                  </div>
                </div>

                <p className="mt-3 text-xs text-muted-foreground">
                  {stream.baselineLoaded
                    ? "Baseline loaded."
                    : "Baseline not loaded yet."}
                </p>
              </article>
            ))}
          </div>

          {availableStreamTypes.length > 0 ? (
            <div className="space-y-2 rounded-lg border border-dashed border-border p-4">
              <p className="text-sm font-medium">Add stream</p>
              <div className="flex flex-wrap gap-2">
                {availableStreamTypes.map((type) => (
                  <Button
                    key={type}
                    type="button"
                    variant="outline"
                    size="sm"
                    disabled={!canEditAll || saving}
                    onClick={() =>
                      setStreams((current) =>
                        insertActiveStream(current, {
                          type,
                          label: VALUE_STREAM_META[type].label,
                          enabled: true,
                          baselineLoaded: false,
                          shortLabel: VALUE_STREAM_META[type].shortLabel,
                          description: VALUE_STREAM_META[type].description,
                        }),
                      )
                    }
                  >
                    <Plus className="size-4" />
                    {VALUE_STREAM_META[type].shortLabel}
                  </Button>
                ))}
              </div>
            </div>
          ) : null}
        </section>

        {archivedStreams.length > 0 ? (
          <section className="space-y-3">
            <div>
              <p className="text-sm font-medium">Archived streams</p>
              <p className="text-xs text-muted-foreground">
                Re-enable when this engagement needs the stream again.
              </p>
            </div>
            <div className="space-y-3">
              {archivedStreams.map((stream) => (
                <article
                  key={stream.type}
                  className="rounded-lg border border-border bg-muted/10 p-4"
                >
                  <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                    <div>
                      <p className="text-sm font-semibold">{stream.label}</p>
                      <p className="text-xs text-muted-foreground">
                        {stream.shortLabel}
                      </p>
                    </div>
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      disabled={!canEditAll || saving}
                      onClick={() =>
                        setStreams((current) =>
                          setStreamEnabled(current, stream.type, true),
                        )
                      }
                    >
                      <ArchiveRestore className="size-4" />
                      Re-enable
                    </Button>
                  </div>
                  {stream.baselineLoaded ? (
                    <p className="mt-3 text-xs text-status-warning-foreground">
                      Archived only. Loaded artefacts stay until re-enabled.
                    </p>
                  ) : null}
                </article>
              ))}
            </div>
          </section>
        ) : null}

        {statusMessage ? (
          <StatusBanner
            variant={statusMessage === "Config saved." ? "success" : "error"}
            message={statusMessage}
            onDismiss={() => setStatusMessage(null)}
          />
        ) : null}

        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div className="text-sm text-muted-foreground">
            {!canEditAll
              ? "Read-only for stakeholders."
              : invalidLabel
                ? "Each stream needs a label."
                : "Consultants control saved engagement scope."}
          </div>
          {canEditAll ? (
            <Button
              type="button"
              size="sm"
              className="gap-2"
              disabled={
                saving ||
                !dirty ||
                functionUnits.length < 1 ||
                activeStreams.length < 1 ||
                Boolean(invalidLabel)
              }
              onClick={() => void handleSave()}
            >
              {saving ? (
                <Loader2 className="size-4 animate-spin" />
              ) : (
                <Save className="size-4" />
              )}
              Save config
            </Button>
          ) : null}
        </div>
      </CardContent>
    </Card>
  );
}
