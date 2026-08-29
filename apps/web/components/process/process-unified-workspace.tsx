"use client";

import { useState } from "react";
import { DenseSurfaceChrome } from "@/components/engagements/dense-surface";
import { ProcessModelWorkspace } from "@/components/process-model/process-model-workspace";
import { ProcessWorkspace } from "@/components/process/process-workspace";
import { Button } from "@/components/ui/button";
import type { FunctionalUnit, ValueStreamType } from "@/lib/types";

interface ProcessUnifiedWorkspaceProps {
  engagementId: string;
  streamType: ValueStreamType;
  loadedStreams: ValueStreamType[];
  industry?: string;
  functionUnits?: FunctionalUnit[];
  initialView?: "steps" | "bpmn";
}

/** One Process surface: Steps (Actor–Method) default + editable BPMN diagram. */
export function ProcessUnifiedWorkspace({
  engagementId,
  streamType,
  loadedStreams,
  industry,
  functionUnits,
  initialView = "steps",
}: ProcessUnifiedWorkspaceProps): React.ReactNode {
  const [view, setView] = useState<"steps" | "bpmn">(initialView);

  return (
    <div className="mx-auto flex max-w-[1600px] flex-col gap-4">
      <DenseSurfaceChrome
        header={
          <div className="flex flex-wrap items-center gap-2">
            <Button
              size="sm"
              variant={view === "steps" ? "default" : "outline"}
              onClick={() => setView("steps")}
            >
              Steps
            </Button>
            <Button
              size="sm"
              variant={view === "bpmn" ? "default" : "outline"}
              onClick={() => setView("bpmn")}
            >
              BPMN diagram
            </Button>
            <p className="text-xs text-muted-foreground">
              Steps for actors and dataflow · BPMN is the stored, editable diagram
            </p>
          </div>
        }
      >
        {view === "steps" ? (
          <ProcessModelWorkspace
            engagementId={engagementId}
            streamType={streamType}
            functionUnits={functionUnits}
            hideDiagramToggle
          />
        ) : (
          <ProcessWorkspace
            engagementId={engagementId}
            streamType={streamType}
            loadedStreams={loadedStreams}
            industry={industry}
            functionUnits={functionUnits}
            showRefreshSteps
            hideProcessModelLink
          />
        )}
      </DenseSurfaceChrome>
    </div>
  );
}
