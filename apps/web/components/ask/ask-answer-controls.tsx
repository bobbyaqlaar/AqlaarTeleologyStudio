"use client";

import { FUNCTION_UNITS } from "@/lib/constants/function-units";
import { SYSTEM_CATALOG } from "@/lib/constants/systems";
import type { AskAnswer, AskPrompt } from "@/lib/ask/types";
import type { FunctionalUnit } from "@/lib/types";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useState } from "react";

interface AskAnswerControlsProps {
  prompt: AskPrompt;
  busy: boolean;
  onAnswer: (answer: AskAnswer) => void;
}

export function AskAnswerControls({
  prompt,
  busy,
  onAnswer,
}: AskAnswerControlsProps): React.ReactNode {
  const [label, setLabel] = useState("");
  const [freeText, setFreeText] = useState("");

  if (prompt.answerKind === "function_unit") {
    return (
      <div className="flex flex-wrap gap-1.5">
        {FUNCTION_UNITS.map((unit) => (
          <Button
            key={unit.id}
            size="sm"
            variant="outline"
            disabled={busy}
            className="gap-1.5"
            onClick={() =>
              onAnswer({ functionUnit: unit.id as FunctionalUnit })
            }
          >
            <span
              className={`size-1.5 rounded-full ${unit.dotClass}`}
              aria-hidden
            />
            {unit.label}
          </Button>
        ))}
      </div>
    );
  }

  if (prompt.answerKind === "systems") {
    return (
      <div className="flex flex-wrap gap-1.5">
        {SYSTEM_CATALOG.slice(0, 8).map((system) => (
          <Button
            key={system.id}
            size="sm"
            variant="outline"
            disabled={busy}
            onClick={() => onAnswer({ systems: [system.id] })}
          >
            {system.label}
          </Button>
        ))}
      </div>
    );
  }

  if (prompt.answerKind === "label") {
    return (
      <div className="flex gap-2">
        <Input
          value={label}
          onChange={(e) => setLabel(e.target.value)}
          placeholder="New label"
          disabled={busy}
        />
        <Button
          size="sm"
          disabled={busy || !label.trim()}
          onClick={() => onAnswer({ label: label.trim() })}
        >
          Save
        </Button>
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-2">
      <Input
        value={freeText}
        onChange={(e) => setFreeText(e.target.value)}
        placeholder="Note for parking lot…"
        disabled={busy}
      />
      <Button
        size="sm"
        disabled={busy || !freeText.trim()}
        onClick={() => onAnswer({ freeText: freeText.trim() })}
      >
        Park note
      </Button>
    </div>
  );
}
