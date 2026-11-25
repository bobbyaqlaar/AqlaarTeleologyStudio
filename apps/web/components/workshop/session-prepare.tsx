"use client";

import { FUNCTION_UNIT_MAP } from "@/lib/constants/function-units";
import type { FunctionalUnit } from "@/lib/types";
import {
  functionUnitsOnTasks,
  subProcessChoices,
  subProcessLabel,
  type PlanTask,
  type SessionAttendee,
  type SessionPlan,
} from "@/lib/workshop/session-plan";
import { Button } from "@/components/ui/button";

function unitLabel(unit: string): string {
  if (unit in FUNCTION_UNIT_MAP) {
    return FUNCTION_UNIT_MAP[unit as FunctionalUnit].label;
  }
  return unit;
}

function toggle(values: readonly string[], value: string, on: boolean): string[] {
  if (on) {
    return values.includes(value) ? [...values] : [...values, value];
  }
  return values.filter((item) => item !== value);
}

export function SessionPrepare({
  tasks,
  attendees,
  plan,
  onPlan,
  decision,
  onStart,
}: {
  tasks: readonly PlanTask[];
  attendees: readonly SessionAttendee[];
  plan: SessionPlan;
  onPlan: (plan: SessionPlan) => void;
  decision: { status: "not-prepared" | "no-steps" | "ready"; reason: string | null };
  onStart: () => void;
}): React.ReactNode {
  const processes = subProcessChoices(tasks.map((task) => task.id));
  const units = functionUnitsOnTasks(tasks);

  return (
    <div className="mx-auto flex w-full max-w-3xl flex-col gap-6 p-6">
      <div>
        <h1 className="text-2xl font-semibold">Prepare the session</h1>
        <p className="mt-2 text-sm text-muted-foreground">
          Choose the sub-processes, function units, attendees, or changed steps
          this workshop covers. The slides and the questions follow that plan.
          Nothing selected is not the full catalog.
        </p>
      </div>

      <fieldset className="space-y-2">
        <legend className="text-sm font-medium">Sub-processes</legend>
        {processes.length === 0 ? (
          <p className="text-sm text-muted-foreground">No steps are loaded.</p>
        ) : (
          processes.map((choice) => (
            <label
              key={choice.code}
              className="flex items-center gap-3 rounded-lg border border-border px-3 py-2 text-sm"
            >
              <input
                type="checkbox"
                className="size-4 accent-primary"
                checked={plan.subProcesses.includes(choice.code)}
                onChange={(event) =>
                  onPlan({
                    ...plan,
                    subProcesses: toggle(
                      plan.subProcesses,
                      choice.code,
                      event.target.checked,
                    ),
                  })
                }
              />
              <span>{subProcessLabel(choice)}</span>
            </label>
          ))
        )}
      </fieldset>

      <fieldset className="space-y-2">
        <legend className="text-sm font-medium">Function units</legend>
        {units.length === 0 ? (
          <p className="text-sm text-muted-foreground">
            No step has a function unit yet.
          </p>
        ) : (
          units.map((unit) => (
            <label
              key={unit}
              className="flex items-center gap-3 rounded-lg border border-border px-3 py-2 text-sm"
            >
              <input
                type="checkbox"
                className="size-4 accent-primary"
                checked={plan.functionUnits.includes(unit)}
                onChange={(event) =>
                  onPlan({
                    ...plan,
                    functionUnits: toggle(
                      plan.functionUnits,
                      unit,
                      event.target.checked,
                    ),
                  })
                }
              />
              <span>{unitLabel(unit)}</span>
            </label>
          ))
        )}
      </fieldset>

      <label className="flex items-center gap-3 rounded-lg border border-border px-3 py-2 text-sm">
        <input
          type="checkbox"
          className="size-4 accent-primary"
          checked={plan.changedOnly}
          onChange={(event) =>
            onPlan({ ...plan, changedOnly: event.target.checked })
          }
        />
        <span>Only steps that differ from the baseline</span>
      </label>

      <fieldset className="space-y-2">
        <legend className="text-sm font-medium">Attendees</legend>
        {attendees.length === 0 ? (
          <p className="text-sm text-muted-foreground">
            No participants are on this engagement.
          </p>
        ) : (
          attendees.map((person) => {
            const unitsForPerson =
              person.functionUnits.length === 0
                ? "no function unit on the participant record"
                : person.functionUnits.map(unitLabel).join(", ");
            return (
              <label
                key={person.userId}
                className="flex items-center gap-3 rounded-lg border border-border px-3 py-2 text-sm"
              >
                <input
                  type="checkbox"
                  className="size-4 accent-primary"
                  checked={plan.attendeeIds.includes(person.userId)}
                  onChange={(event) =>
                    onPlan({
                      ...plan,
                      attendeeIds: toggle(
                        plan.attendeeIds,
                        person.userId,
                        event.target.checked,
                      ),
                    })
                  }
                />
                <span>
                  {person.displayName} · {unitsForPerson}
                </span>
              </label>
            );
          })
        )}
      </fieldset>

      {decision.status === "not-prepared" ? (
        <p className="text-sm text-muted-foreground">
          Choose a sub-process, a function unit, changed steps, or an attendee.
        </p>
      ) : null}
      {decision.status === "no-steps" ? (
        <p className="text-sm text-muted-foreground">{decision.reason}</p>
      ) : null}

      <Button type="button" disabled={decision.status !== "ready"} onClick={onStart}>
        Start session
      </Button>
    </div>
  );
}
