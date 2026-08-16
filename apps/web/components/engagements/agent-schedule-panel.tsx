"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { Bot, Loader2, Save } from "lucide-react";
import { VALUE_STREAM_META } from "@/lib/constants/value-streams";
import { formatDateTime } from "@/lib/format/datetime";
import { useRole } from "@/lib/context/role-context";
import { agentScheduleService } from "@/lib/api/agent-schedule-service";
import type {
  AgentSchedule,
  AgentScheduleJobType,
  UpdateAgentScheduleInput,
  ValueStream,
  ValueStreamType,
} from "@/lib/types";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";

interface AgentSchedulePanelProps {
  engagementId: string;
  valueStreams: ValueStream[];
}

interface ScheduleDraft {
  streamType: ValueStreamType;
  jobType: AgentScheduleJobType;
  enabled: boolean;
  intervalHoursInput: string;
  lastRunAt: string | null;
  nextDueAt: string | null;
}

interface ScheduleStreamRow {
  id: string;
  streamType: ValueStreamType;
  baselineLoaded: boolean;
  jobs: ScheduleDraft[];
}

const DEFAULT_INTERVAL_HOURS = 24;
const JOB_META: Record<
  AgentScheduleJobType,
  { label: string; helper: string }
> = {
  "process-tags": {
    label: "Process tags",
    helper: "Draft function and system tags for process steps.",
  },
  "ontology-links": {
    label: "Ontology links",
    helper: "Draft BPMN-to-ontology links after graph setup.",
  },
};
const JOB_ORDER: AgentScheduleJobType[] = ["process-tags", "ontology-links"];

function scheduleKey(
  streamType: ValueStreamType,
  jobType: AgentScheduleJobType,
): string {
  return `${streamType}:${jobType}`;
}

function toDraft(
  streamType: ValueStreamType,
  jobType: AgentScheduleJobType,
  schedule?: AgentSchedule,
): ScheduleDraft {
  return {
    streamType,
    jobType,
    enabled: schedule?.enabled ?? false,
    intervalHoursInput: String(
      schedule?.intervalHours ?? DEFAULT_INTERVAL_HOURS,
    ),
    lastRunAt: schedule?.lastRunAt ?? null,
    nextDueAt: schedule?.nextDueAt ?? null,
  };
}

function normalizeIntervalHours(value: string): number {
  const parsed = Number.parseInt(value, 10);
  if (Number.isNaN(parsed) || parsed < 1) {
    return 1;
  }
  return parsed;
}

function serializeRows(rows: ScheduleStreamRow[]): UpdateAgentScheduleInput[] {
  return rows.flatMap((row) =>
    row.jobs.map((job) => ({
      streamType: job.streamType,
      jobType: job.jobType,
      enabled: job.enabled,
      intervalHours: normalizeIntervalHours(job.intervalHoursInput),
    })),
  );
}

function buildRows(
  valueStreams: ValueStream[],
  schedules: AgentSchedule[],
): ScheduleStreamRow[] {
  const byKey = new Map<string, AgentSchedule>(
    schedules.map((schedule) => [
      scheduleKey(schedule.streamType, schedule.jobType),
      schedule,
    ]),
  );

  return [...valueStreams]
    .sort((left, right) => Number(right.baselineLoaded) - Number(left.baselineLoaded))
    .map((stream) => ({
      id: stream.id,
      streamType: stream.type,
      baselineLoaded: stream.baselineLoaded,
      jobs: JOB_ORDER.map((jobType) =>
        toDraft(stream.type, jobType, byKey.get(scheduleKey(stream.type, jobType))),
      ),
    }));
}

function formatScheduleTimestamp(value: string | null): string | null {
  if (!value) {
    return null;
  }
  return formatDateTime(value);
}

export function AgentSchedulePanel({
  engagementId,
  valueStreams,
}: AgentSchedulePanelProps): React.ReactNode {
  const { canEdit } = useRole();
  const [rows, setRows] = useState<ScheduleStreamRow[]>(() =>
    buildRows(valueStreams, []),
  );
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [loadMessage, setLoadMessage] = useState<string | null>(null);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [initialSnapshot, setInitialSnapshot] = useState<string>(() =>
    JSON.stringify(serializeRows(buildRows(valueStreams, []))),
  );

  const loadSchedules = useCallback(async (): Promise<void> => {
    setLoading(true);
    setLoadMessage(null);
    setStatusMessage(null);
    try {
      const schedules = await agentScheduleService.list(engagementId);
      const nextRows = buildRows(valueStreams, schedules);
      setRows(nextRows);
      setInitialSnapshot(JSON.stringify(serializeRows(nextRows)));
    } catch (error) {
      const fallbackRows = buildRows(valueStreams, []);
      setRows(fallbackRows);
      setInitialSnapshot(JSON.stringify(serializeRows(fallbackRows)));
      setLoadMessage(
        error instanceof Error
          ? `${error.message} Showing default disabled schedules.`
          : "Could not load saved schedules. Showing default disabled schedules.",
      );
    } finally {
      setLoading(false);
    }
  }, [engagementId, valueStreams]);

  useEffect(() => {
    void loadSchedules();
  }, [loadSchedules]);

  const dirty = useMemo(
    () => JSON.stringify(serializeRows(rows)) !== initialSnapshot,
    [initialSnapshot, rows],
  );

  const updateJob = useCallback(
    (
      streamType: ValueStreamType,
      jobType: AgentScheduleJobType,
      updater: (job: ScheduleDraft) => ScheduleDraft,
    ): void => {
      setRows((current) =>
        current.map((row) => {
          if (row.streamType !== streamType) {
            return row;
          }
          return {
            ...row,
            jobs: row.jobs.map((job) =>
              job.jobType === jobType ? updater(job) : job,
            ),
          };
        }),
      );
    },
    [],
  );

  const handleSave = async (): Promise<void> => {
    setSaving(true);
    setStatusMessage(null);
    try {
      const updated = await agentScheduleService.update(
        engagementId,
        serializeRows(rows),
      );
      const nextRows = buildRows(valueStreams, updated);
      setRows(nextRows);
      setInitialSnapshot(JSON.stringify(serializeRows(nextRows)));
      setStatusMessage("Schedules saved.");
    } catch (error) {
      setStatusMessage(
        error instanceof Error ? error.message : "Could not save schedules.",
      );
    } finally {
      setSaving(false);
    }
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2 text-base">
          <Bot className="size-4 text-primary" />
          Agent schedules
        </CardTitle>
        <CardDescription>
          Runs when ops cron calls the API; drafts only - review before accept.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {loadMessage ? (
          <p className="text-sm text-muted-foreground">{loadMessage}</p>
        ) : null}

        {loading ? (
          <div className="space-y-3">
            {rows.map((row) => (
              <div
                key={row.id}
                className="rounded-lg border border-border bg-muted/15 p-4"
              >
                <div className="flex items-center justify-between gap-3">
                  <Skeleton className="h-5 w-40" />
                  <Skeleton className="h-5 w-16" />
                </div>
                <div className="mt-3 grid gap-3 md:grid-cols-2">
                  <Skeleton className="h-28 w-full" />
                  <Skeleton className="h-28 w-full" />
                </div>
              </div>
            ))}
          </div>
        ) : (
          <div className="space-y-3">
            {rows.map((row) => {
              const streamMeta = VALUE_STREAM_META[row.streamType];
              return (
                <section
                  key={row.id}
                  className="rounded-lg border border-border bg-muted/15 p-4"
                >
                  <div className="flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
                    <div>
                      <p className="text-sm font-semibold">{streamMeta.label}</p>
                      <p className="text-xs text-muted-foreground">
                        {streamMeta.description}
                      </p>
                    </div>
                    <Badge variant={row.baselineLoaded ? "default" : "secondary"}>
                      {row.baselineLoaded ? "Baseline loaded" : "Load baseline first"}
                    </Badge>
                  </div>

                  {!row.baselineLoaded ? (
                    <p className="mt-3 text-xs text-muted-foreground">
                      Schedule edits unlock after this stream baseline is loaded.
                    </p>
                  ) : null}

                  <div className="mt-4 grid gap-3 md:grid-cols-2">
                    {row.jobs.map((job) => {
                      const lastRun = formatScheduleTimestamp(job.lastRunAt);
                      const nextDue = formatScheduleTimestamp(job.nextDueAt);
                      const disabled = !canEdit || !row.baselineLoaded || saving;
                      const inputId = `${row.streamType}-${job.jobType}-interval`;
                      const toggleId = `${row.streamType}-${job.jobType}-enabled`;

                      return (
                        <article
                          key={job.jobType}
                          className="rounded-lg border border-border bg-background p-3"
                        >
                          <div className="flex items-start justify-between gap-3">
                            <div>
                              <label
                                htmlFor={toggleId}
                                className="text-sm font-medium"
                              >
                                {JOB_META[job.jobType].label}
                              </label>
                              <p className="mt-1 text-xs text-muted-foreground">
                                {JOB_META[job.jobType].helper}
                              </p>
                            </div>
                            <input
                              id={toggleId}
                              type="checkbox"
                              className="mt-0.5 size-4 accent-primary"
                              checked={job.enabled}
                              disabled={disabled}
                              onChange={(event) =>
                                updateJob(row.streamType, job.jobType, (current) => ({
                                  ...current,
                                  enabled: event.target.checked,
                                }))
                              }
                            />
                          </div>

                          <div className="mt-4 space-y-3">
                            <div className="space-y-1.5">
                              <label
                                htmlFor={inputId}
                                className="text-xs font-medium text-muted-foreground"
                              >
                                Interval hours
                              </label>
                              <Input
                                id={inputId}
                                type="number"
                                min={1}
                                inputMode="numeric"
                                value={job.intervalHoursInput}
                                disabled={disabled}
                                onChange={(event) =>
                                  updateJob(row.streamType, job.jobType, (current) => ({
                                    ...current,
                                    intervalHoursInput: event.target.value,
                                  }))
                                }
                                onBlur={() =>
                                  updateJob(row.streamType, job.jobType, (current) => ({
                                    ...current,
                                    intervalHoursInput: String(
                                      normalizeIntervalHours(current.intervalHoursInput),
                                    ),
                                  }))
                                }
                              />
                            </div>

                            <div className="space-y-1 text-xs text-muted-foreground">
                              <p>
                                Last run:{" "}
                                <span className="text-foreground/90">
                                  {lastRun ?? "Never"}
                                </span>
                              </p>
                              {nextDue ? (
                                <p>
                                  Next due:{" "}
                                  <span className="text-foreground/90">
                                    {nextDue}
                                  </span>
                                </p>
                              ) : null}
                            </div>
                          </div>
                        </article>
                      );
                    })}
                  </div>
                </section>
              );
            })}
          </div>
        )}

        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div className="text-sm text-muted-foreground">
            {canEdit
              ? statusMessage ?? "Consultants control saved schedule preferences."
              : "Read-only for stakeholders."}
          </div>
          {canEdit ? (
            <Button
              size="sm"
              className="gap-2"
              disabled={loading || saving || !dirty}
              onClick={() => void handleSave()}
            >
              {saving ? (
                <Loader2 className="size-4 animate-spin" />
              ) : (
                <Save className="size-4" />
              )}
              Save schedules
            </Button>
          ) : null}
        </div>
      </CardContent>
    </Card>
  );
}
