import type { FunctionalUnit, ValueStreamType } from "@/lib/types";

export type AskMode = "rail" | "focus" | "discuss";

export type AskArtefactType =
  | "bpmn_step"
  | "owl_class"
  | "teleology_row"
  | "stream";

export type AskAnswerKind =
  | "function_unit"
  | "systems"
  | "label"
  | "free_text"
  | "confirm_big_move";

export type AskPrompt = {
  id: string;
  kind: "fixed" | "gap";
  artefactType: AskArtefactType;
  artefactId: string;
  artefactLabel: string;
  streamType: ValueStreamType;
  question: string;
  answerKind: AskAnswerKind;
  suggested?: {
    functionUnit?: FunctionalUnit;
    systems?: string[];
    label?: string;
  };
};

export type AskAnswer = {
  functionUnit?: FunctionalUnit | null;
  systems?: string[] | null;
  label?: string | null;
  freeText?: string;
};

export type AskStepInput = {
  id: string;
  name: string;
  functionUnit?: string | null;
  systems?: string[];
  labelOverride?: string | null;
};

export type AskObjectiveInput = {
  id: string;
  functionUnit?: string | null;
  goals: string[];
  gaps: string[];
  ambitions: string[];
  implementingStepIds: string[];
};
