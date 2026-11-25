import { FUNCTION_UNIT_MAP } from "@/lib/constants/function-units";
import type { FunctionalUnit } from "@/lib/types";
import {
  buildSlides,
  type WorkshopData,
  type WorkshopSlide,
} from "@/lib/workshop/types";

export interface PlanTask {
  id: string;
  functionUnit?: string | null;
  differsFromBaseline?: boolean;
}

export interface SessionAttendee {
  userId: string;
  displayName: string;
  functionUnits: readonly string[];
}

export interface SessionPlan {
  subProcesses: readonly string[];
  functionUnits: readonly string[];
  changedOnly: boolean;
  attendeeIds: readonly string[];
}

export const EMPTY_SESSION_PLAN: SessionPlan = {
  subProcesses: [],
  functionUnits: [],
  changedOnly: false,
  attendeeIds: [],
};

export interface SubProcessChoice {
  code: string;
  depth: 0 | 2 | 3;
  stepCount: number;
}

export interface PlanDecision<S> {
  status: "not-prepared" | "no-steps" | "ready";
  reason: string | null;
  streams: S[];
  omitted: string[];
  /** Null when the plan does not filter by function unit. */
  units: readonly string[] | null;
}

/** APQC code from a baseline task id. `Task_3_4_1_1` is `3.4.1.1`. */
export function taskApqcCode(taskId: string): string | null {
  const match = /^Task_(\d+(?:_\d+)+)$/.exec(taskId);
  if (!match) {
    return null;
  }
  return match[1].replaceAll("_", ".");
}

export function subProcessChoices(taskIds: readonly string[]): SubProcessChoice[] {
  const counts = new Map<string, SubProcessChoice>();
  const bump = (code: string, depth: 0 | 2 | 3): void => {
    const current = counts.get(code);
    if (current) {
      current.stepCount += 1;
      return;
    }
    counts.set(code, { code, depth, stepCount: 1 });
  };
  for (const taskId of taskIds) {
    const code = taskApqcCode(taskId);
    if (!code) {
      bump("no-code", 0);
      continue;
    }
    const parts = code.split(".");
    if (parts.length >= 2) {
      bump(parts.slice(0, 2).join("."), 2);
    }
    if (parts.length >= 3) {
      bump(parts.slice(0, 3).join("."), 3);
    }
  }
  return [...counts.values()].sort((left, right) => {
    if (left.depth !== right.depth) {
      return left.depth - right.depth;
    }
    return left.code.localeCompare(right.code);
  });
}

export function subProcessLabel(choice: SubProcessChoice): string {
  const steps = `${choice.stepCount} steps`;
  if (choice.code === "no-code") {
    return `No sub-process code · ${steps}`;
  }
  const level = choice.depth === 2 ? "L2" : "L3";
  return `${level} ${choice.code} · ${steps}`;
}

export function functionUnitsOnTasks(
  tasks: readonly { functionUnit?: string | null }[],
): string[] {
  const seen = new Set<string>();
  const units: string[] = [];
  for (const task of tasks) {
    if (!task.functionUnit || seen.has(task.functionUnit)) {
      continue;
    }
    seen.add(task.functionUnit);
    units.push(task.functionUnit);
  }
  return units;
}

function unitLabel(unit: string): string {
  if (unit in FUNCTION_UNIT_MAP) {
    return FUNCTION_UNIT_MAP[unit as FunctionalUnit].label;
  }
  return unit;
}

function codeSelected(code: string | null, selected: readonly string[]): boolean {
  if (code === null) {
    return selected.includes("no-code");
  }
  return selected.some(
    (item) => item !== "no-code" && (code === item || code.startsWith(`${item}.`)),
  );
}

export function sessionPlanLabel(
  plan: SessionPlan,
  attendees: readonly SessionAttendee[],
): string {
  const parts: string[] = [];
  if (plan.subProcesses.length > 0) {
    parts.push(`Sub-processes ${plan.subProcesses.join(", ")}`);
  }
  const selected = attendees.filter((person) =>
    plan.attendeeIds.includes(person.userId),
  );
  const units = [
    ...new Set([
      ...plan.functionUnits,
      ...selected.flatMap((person) => person.functionUnits),
    ]),
  ];
  if (units.length > 0) {
    parts.push(`Function units ${units.map(unitLabel).join(", ")}`);
  }
  if (plan.changedOnly) {
    parts.push("Changed steps only");
  }
  if (selected.length > 0) {
    parts.push(`Attendees ${selected.map((person) => person.displayName).join(", ")}`);
  }
  return parts.join(" · ");
}

export function planStreams<
  T extends PlanTask,
  S extends { streamType: string; tasks: readonly T[] },
>(
  streams: readonly S[],
  plan: SessionPlan,
  attendees: readonly SessionAttendee[],
): PlanDecision<S> {
  const selected = attendees.filter((person) =>
    plan.attendeeIds.includes(person.userId),
  );
  const units = [
    ...new Set([
      ...plan.functionUnits,
      ...selected.flatMap((person) => person.functionUnits),
    ]),
  ];
  const subActive = plan.subProcesses.length > 0;
  const unitActive = units.length > 0 || selected.length > 0;
  const empty: PlanDecision<S> = {
    status: "not-prepared",
    reason: null,
    streams: [],
    omitted: [],
    units: null,
  };
  if (!subActive && !plan.changedOnly && !unitActive) {
    return empty;
  }
  if (selected.length > 0 && units.length === 0) {
    return {
      status: "no-steps",
      reason: "Selected attendees have no function unit on the participant record.",
      streams: [],
      omitted: streams.map((stream) => stream.streamType),
      units: [],
    };
  }
  const scoped: S[] = [];
  const omitted: string[] = [];
  for (const stream of streams) {
    const tasks = stream.tasks.filter((task) => {
      if (subActive && !codeSelected(taskApqcCode(task.id), plan.subProcesses)) {
        return false;
      }
      if (unitActive && (!task.functionUnit || !units.includes(task.functionUnit))) {
        return false;
      }
      if (plan.changedOnly && task.differsFromBaseline !== true) {
        return false;
      }
      return true;
    });
    if (tasks.length === 0) {
      omitted.push(stream.streamType);
      continue;
    }
    scoped.push({ ...stream, tasks });
  }
  if (scoped.length === 0) {
    const reason = plan.changedOnly && !subActive && !unitActive
      ? "No step differs from the baseline."
      : "No steps match this session plan.";
    return {
      status: "no-steps",
      reason,
      streams: [],
      omitted,
      units: unitActive ? units : null,
    };
  }
  return {
    status: "ready",
    reason: null,
    streams: scoped,
    omitted,
    units: unitActive ? units : null,
  };
}

export function objectivesForPlan<
  T extends {
    functionUnit?: string | null;
    implementingStepIds: readonly string[];
  },
>(
  objectives: readonly T[],
  scopedTaskIds: ReadonlySet<string>,
  units: readonly string[] | null,
): T[] {
  return objectives.filter((objective) => {
    if (objective.implementingStepIds.some((id) => scopedTaskIds.has(id))) {
      return true;
    }
    if (objective.implementingStepIds.length > 0 || units === null) {
      return false;
    }
    return objective.functionUnit != null && units.includes(objective.functionUnit);
  });
}

/** Slides for a prepared plan. An unprepared plan is no deck, not every step. */
export function slidesForPlan(
  data: WorkshopData,
  plan: SessionPlan,
  attendees: readonly SessionAttendee[],
): WorkshopSlide[] {
  const decision = planStreams(data.streams, plan, attendees);
  if (decision.status !== "ready") {
    return [];
  }
  return buildSlides({ streams: decision.streams, alignment: data.alignment });
}
