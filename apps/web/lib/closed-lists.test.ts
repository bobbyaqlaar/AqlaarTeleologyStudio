import assert from "node:assert/strict";
import { test } from "node:test";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";

import { AskAnswerControls } from "@/components/ask/ask-answer-controls";
import { FieldMapTable } from "@/components/connectors/field-map-table";
import { StreamIntroSlide } from "@/components/workshop/workshop-slides";
import { SYSTEM_CATALOG } from "@/lib/constants/systems";
import type { AskPrompt } from "@/lib/ask/types";

// PB-113. Step 1 makes `custom-*` processes and functions, and the API takes
// them. A screen that looks one up in a closed list must still draw it.

test("the presenter introduces a custom process with a custom function", () => {
  const html = renderToStaticMarkup(
    createElement(StreamIntroSlide, {
      stream: {
        streamType: "custom-claims-intake",
        approvalStatus: "draft",
        tasks: [
          { id: "t1", name: "Open claim", functionUnit: "custom-loss-team", systems: [] },
        ],
        classes: [],
        teleologyRows: [],
        comments: [],
      },
    }),
  );
  assert.match(html, /Claims Intake<\/h2>/);
  assert.match(html, /Loss Team/);
});

test("a field mapping on a custom process shows the process's name", () => {
  const html = renderToStaticMarkup(
    createElement(FieldMapTable, {
      mappings: [
        {
          id: "m1",
          engagementId: "eng-1",
          connectorType: "jira",
          sourceField: "status",
          targetField: "status",
          targetType: "bpmn_task",
          targetLabel: "Open claim",
          streamType: "custom-claims-intake",
        },
      ],
      canEdit: false,
      savingId: null,
      onUpdate: () => undefined,
    }),
  );
  assert.match(html, /Claims Intake/);
});

test("every system an Ask question offers has its name on the button", () => {
  const prompt: AskPrompt = {
    id: "p1",
    kind: "gap",
    artefactType: "bpmn_step",
    artefactId: "t1",
    artefactLabel: "Open claim",
    streamType: "o2c",
    question: "Which systems?",
    answerKind: "systems",
  };
  const html = renderToStaticMarkup(
    createElement(AskAnswerControls, {
      prompt,
      busy: false,
      onAnswer: () => undefined,
    }),
  );
  for (const system of SYSTEM_CATALOG.slice(0, 8)) {
    assert.ok(html.includes(`>${system.name}<`), `no button reads ${system.name}`);
  }
});
