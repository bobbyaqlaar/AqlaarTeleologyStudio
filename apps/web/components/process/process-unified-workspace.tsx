"use client";

import { useMemo, useState } from "react";
import { DenseSurfaceChrome } from "@/components/engagements/dense-surface";
import { ParticipatingFunctionsBar } from "@/components/process/participating-functions-bar";
import { ProcessWorkspace } from "@/components/process/process-workspace";
import { ProcessModelWorkspace } from "@/components/process-model/process-model-workspace";
import { StreamTabs } from "@/components/streams/stream-tabs";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import type {
  ParticipatingFunctionsBreakdown,
  StreamDisplayInfo,
} from "@/lib/process/current-flow-model";
import { deriveParticipatingFunctions } from "@/lib/process/current-flow-model";
import type {
  EnterpriseFunction,
  FunctionalUnit,
  ProcessOrigin,
} from "@/lib/types";
import { cn } from "@/lib/utils";

interface ProcessUnifiedWorkspaceProps {
  engagementId: string;
  streamType: string;
  loadedStreams: string[];
  streamDisplays?: StreamDisplayInfo[];
  industry?: string;
  functionUnits?: FunctionalUnit[];
  enterpriseFunctions?: EnterpriseFunction[];
  streamOrigin?: ProcessOrigin;
  initialView?: "steps" | "bpmn";
}

const EMPTY_BREAKDOWN: ParticipatingFunctionsBreakdown =
  deriveParticipatingFunctions([], []);

/** One Current Flow surface: Steps (Actor–Method) default + editable BPMN diagram. */
export function ProcessUnifiedWorkspace({
  engagementId,
  streamType,
  loadedStreams,
  streamDisplays,
  industry,
  functionUnits,
  enterpriseFunctions,
  streamOrigin = "native",
  initialView = "steps",
}: ProcessUnifiedWorkspaceProps): React.ReactNode {
  const [view, setView] = useState<"steps" | "bpmn">(initialView);
  const [breakdown, setBreakdown] =
    useState<ParticipatingFunctionsBreakdown>(EMPTY_BREAKDOWN);

  const activeDisplay = useMemo(
    () => streamDisplays?.find((item) => item.id === streamType),
    [streamDisplays, streamType],
  );
  const provenance =
    activeDisplay?.provenanceLabel ??
    (streamOrigin === "custom"
      ? "Custom process · Created from scratch"
      : streamOrigin === "copied"
        ? "Copied template"
        : "Native template");

  return (
    <div className="mx-auto flex max-w-[1600px] flex-col gap-4">
      <DenseSurfaceChrome
        header={
          <div className="space-y-3">
            <div className="flex flex-wrap items-center gap-2">
              <StreamTabs
                engagementId={engagementId}
                loadedStreams={loadedStreams}
                activeStream={streamType}
                streamDisplays={streamDisplays}
              />
              <Badge
                variant="outline"
                className={cn(
                  "ml-auto",
                  streamOrigin === "copied" &&
                    "border-wizard-copied-border bg-wizard-copied-surface text-wizard-copied-foreground",
                )}
              >
                {provenance}
              </Badge>
            </div>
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
                Both tabs write the stored diagram · editing steps regenerates
                it as a straight line
              </p>
            </div>
            <ParticipatingFunctionsBar breakdown={breakdown} />
          </div>
        }
      >
        {view === "steps" ? (
          <ProcessModelWorkspace
            engagementId={engagementId}
            streamType={streamType}
            functionUnits={functionUnits}
            enterpriseFunctions={enterpriseFunctions}
            streamOrigin={streamOrigin}
            hideDiagramToggle
            onParticipatingChange={setBreakdown}
          />
        ) : (
          <ProcessWorkspace
            engagementId={engagementId}
            streamType={streamType}
            loadedStreams={loadedStreams}
            streamDisplays={streamDisplays}
            industry={industry}
            functionUnits={functionUnits}
            enterpriseFunctions={enterpriseFunctions}
            showRefreshSteps
            hideProcessModelLink
            onParticipatingChange={setBreakdown}
          />
        )}
      </DenseSurfaceChrome>
    </div>
  );
}
