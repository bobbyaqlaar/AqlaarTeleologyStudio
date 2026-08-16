"use client";

import { useCallback } from "react";
import type { AskAnswer, AskPrompt } from "@/lib/ask/types";
import type { FunctionalUnit, ValueStreamType } from "@/lib/types";
import { commentService, processService } from "@/lib/services/process-service";

export interface AskProcessMutationAuthor {
  authorId: string;
  authorName: string;
  role: "consultant" | "stakeholder" | "admin";
}

/**
 * Shared Ask → process mutations (function/systems/label) plus optional
 * free-text comment parking. Callers supply author + free-text behaviour.
 */
export function useAskProcessMutations(input: {
  engagementId: string;
  streamType: ValueStreamType;
  author: AskProcessMutationAuthor;
  onFreeText?: (prompt: AskPrompt, answer: AskAnswer) => Promise<void>;
  onAfterMutation?: () => void | Promise<void>;
}): (prompt: AskPrompt, answer: AskAnswer) => Promise<void> {
  const { engagementId, streamType, author, onFreeText, onAfterMutation } = input;

  return useCallback(
    async (prompt: AskPrompt, answer: AskAnswer): Promise<void> => {
      if (answer.freeText || prompt.answerKind === "free_text") {
        if (onFreeText) {
          await onFreeText(prompt, answer);
          return;
        }
        await commentService.add({
          engagementId,
          streamType,
          authorId: author.authorId,
          authorName: author.authorName,
          role: author.role,
          targetType: "bpmn_element",
          targetId: prompt.artefactId,
          targetLabel: prompt.artefactLabel,
          functionUnit: undefined,
          body: answer.freeText || prompt.question,
          resolved: false,
        });
        return;
      }
      if (prompt.artefactType !== "bpmn_step") {
        throw new Error("Select a process step for this answer");
      }
      if (answer.functionUnit !== undefined) {
        await processService.setFunctionUnit(
          engagementId,
          streamType,
          prompt.artefactId,
          (answer.functionUnit as FunctionalUnit | null) ?? undefined,
        );
      }
      if (answer.systems) {
        await processService.setSystems(
          engagementId,
          streamType,
          prompt.artefactId,
          answer.systems,
        );
      }
      if (answer.label !== undefined && answer.label) {
        await processService.setLabel(
          engagementId,
          streamType,
          prompt.artefactId,
          answer.label,
        );
      }
      await onAfterMutation?.();
    },
    [engagementId, streamType, author, onFreeText, onAfterMutation],
  );
}
