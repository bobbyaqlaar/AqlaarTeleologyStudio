import type {
  AskObjectiveInput,
  AskPrompt,
  AskStepInput,
} from "@/lib/ask/types";
import type { ValueStreamType } from "@/lib/types";

/** Build fixed + gap Ask prompts for a stream. Priority: selection → gaps → fixed. */
export function buildAskPrompts(input: {
  streamType: ValueStreamType;
  steps: AskStepInput[];
  objectives?: AskObjectiveInput[];
  selectedStepId?: string | null;
  unlinkedToObjectives?: number;
}): AskPrompt[] {
  const { streamType, steps, objectives = [], selectedStepId } = input;
  const prompts: AskPrompt[] = [];
  const seen = new Set<string>();

  const push = (prompt: AskPrompt): void => {
    if (seen.has(prompt.id)) {
      return;
    }
    seen.add(prompt.id);
    prompts.push(prompt);
  };

  const selected = selectedStepId
    ? steps.find((s) => s.id === selectedStepId)
    : undefined;

  if (selected) {
    if (!selected.functionUnit) {
      push({
        id: `gap-fn-${selected.id}`,
        kind: "gap",
        artefactType: "bpmn_step",
        artefactId: selected.id,
        artefactLabel: selected.labelOverride || selected.name,
        streamType,
        question: `Who owns “${selected.labelOverride || selected.name}”?`,
        answerKind: "function_unit",
      });
    }
    if (!selected.systems?.length) {
      push({
        id: `gap-sys-${selected.id}`,
        kind: "gap",
        artefactType: "bpmn_step",
        artefactId: selected.id,
        artefactLabel: selected.labelOverride || selected.name,
        streamType,
        question: `Which system runs “${selected.labelOverride || selected.name}”?`,
        answerKind: "systems",
      });
    }
  }

  for (const step of steps) {
    if (!step.functionUnit) {
      push({
        id: `gap-fn-${step.id}`,
        kind: "gap",
        artefactType: "bpmn_step",
        artefactId: step.id,
        artefactLabel: step.labelOverride || step.name,
        streamType,
        question: `Who owns “${step.labelOverride || step.name}”?`,
        answerKind: "function_unit",
      });
    }
  }

  for (const step of steps) {
    if (step.functionUnit && !step.systems?.length) {
      push({
        id: `gap-sys-${step.id}`,
        kind: "gap",
        artefactType: "bpmn_step",
        artefactId: step.id,
        artefactLabel: step.labelOverride || step.name,
        streamType,
        question: `Which system runs “${step.labelOverride || step.name}”?`,
        answerKind: "systems",
      });
    }
  }

  for (const obj of objectives) {
    if (
      (obj.goals.length > 0 || obj.gaps.length > 0) &&
      obj.implementingStepIds.length === 0
    ) {
      const label = obj.goals[0] || obj.gaps[0] || "objective";
      push({
        id: `gap-obj-${obj.id}`,
        kind: "gap",
        artefactType: "teleology_row",
        artefactId: obj.id,
        artefactLabel: label,
        streamType,
        question: `No process step implements “${label}” yet — park a note or tag a step’s owner.`,
        answerKind: "free_text",
      });
    }
  }

  // Fixed fallbacks when queue would otherwise be empty
  if (prompts.length === 0 && steps[0]) {
    const step = steps[0];
    push({
      id: `fixed-fn-${step.id}`,
      kind: "fixed",
      artefactType: "bpmn_step",
      artefactId: step.id,
      artefactLabel: step.labelOverride || step.name,
      streamType,
      question: `Confirm ownership for “${step.labelOverride || step.name}”.`,
      answerKind: "function_unit",
    });
  }

  if (prompts.length === 0) {
    push({
      id: `fixed-stream-${streamType}`,
      kind: "fixed",
      artefactType: "stream",
      artefactId: streamType,
      artefactLabel: streamType.toUpperCase(),
      streamType,
      question: "Anything to park for the review queue before we move on?",
      answerKind: "free_text",
    });
  }

  return prompts;
}
