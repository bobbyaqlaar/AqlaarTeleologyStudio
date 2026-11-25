import type { BpmnElementMeta } from "@/lib/types";

const TASK_TAG_RE =
  /<bpmn:(?:task|userTask|serviceTask|manualTask|scriptTask|businessRuleTask|sendTask|receiveTask)\s+([^>]*?)\/?>/g;

function attr(attrs: string, name: string): string | undefined {
  const match = attrs.match(new RegExp(`${name}="([^"]*)"`));
  return match?.[1];
}

/** Task id/name pairs parsed from BPMN. XML with no tasks is an empty list. */
export function extractTasksFromXml(
  xml: string,
): Array<{ id: string; name: string }> {
  const tasks: Array<{ id: string; name: string }> = [];
  for (const match of xml.matchAll(TASK_TAG_RE)) {
    const id = attr(match[1] ?? "", "id");
    if (id) {
      tasks.push({ id, name: attr(match[1] ?? "", "name") ?? id });
    }
  }
  return tasks;
}

export interface StoredTaskSummary {
  id: string;
  name: string;
  functionUnit?: string;
  systems?: string[];
}

export function tasksFromStoredProcess(state: {
  bpmnXml: string;
  elementMeta: Record<string, BpmnElementMeta>;
}): StoredTaskSummary[] {
  return extractTasksFromXml(state.bpmnXml).map((task) => {
    const meta = state.elementMeta[task.id];
    return {
      id: task.id,
      name: task.name,
      functionUnit: meta?.functionUnit,
      systems: meta?.systems,
    };
  });
}
