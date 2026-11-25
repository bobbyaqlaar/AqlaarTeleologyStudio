import { apiFetch } from "@/lib/api/backend";
import { solutionsService } from "@/lib/api/solutions-service";
import { FUNCTION_UNIT_MAP } from "@/lib/constants/function-units";
import { streamShortLabel } from "@/lib/constants/value-streams";
import { resolveStreamDisplay } from "@/lib/process/current-flow-model";
import { streamIsEnabled } from "@/lib/scope/stream-scope";
import { commentService } from "@/lib/services/process-service";
import { engagementService } from "@/lib/services/engagement-service";
import { teleologyService } from "@/lib/services/teleology-service";
import {
  consultantAcceptedStatus,
  summariseReviewStatuses,
} from "@/lib/review/queue-status";
import type {
  ApprovalStatus,
  Engagement,
  ReviewQueue,
  ReviewQueueItem,
  ValueStreamType,
} from "@/lib/types";

function buildSummary(items: ReviewQueueItem[]): ReviewQueue["summary"] {
  return summariseReviewStatuses(items.map((item) => item.approvalStatus));
}

async function setStreamApproval(
  engagementId: string,
  streamType: ValueStreamType,
  approvalStatus: ApprovalStatus,
): Promise<Engagement | null> {
  return apiFetch<Engagement>(
    `/api/v1/engagements/${engagementId}/streams/${streamType}/approval`,
    { method: "PATCH", body: JSON.stringify({ approvalStatus }) },
  );
}

async function buildQueue(engagementId: string): Promise<ReviewQueue> {
  const [engagement, teleology, openComments] = await Promise.all([
    engagementService.get(engagementId),
    teleologyService.getMatrix(engagementId),
    commentService.listOpen(engagementId),
  ]);

  const [allOptions, allInitiatives] = await Promise.all([
    solutionsService.listOptions(engagementId),
    solutionsService.listInitiatives(engagementId),
  ]);
  const acceptedOptions = allOptions.filter((o) => o.status === "accepted");
  const acceptedInitiatives = allInitiatives.filter(
    (i) => i.status === "accepted",
  );

  const items: ReviewQueueItem[] = [];

  const enabledTypes = engagement
    ? new Set(
        engagement.valueStreams
          .filter((stream) => streamIsEnabled(stream))
          .map((stream) => stream.type),
      )
    : null;

  if (engagement) {
    for (const stream of engagement.valueStreams) {
      if (
        !streamIsEnabled(stream) ||
        !stream.baselineLoaded ||
        stream.approvalStatus === "draft"
      ) {
        continue;
      }
      const display = resolveStreamDisplay(
        stream.type,
        engagement.industry,
        engagement.valueStreams,
        engagement.valueStreamConfig,
      );
      items.push({
        id: `stream:${stream.type}`,
        engagementId,
        artefactType: "value_stream",
        streamType: stream.type,
        title: display.label,
        subtitle: "Process map, ontology links, and stream bundle",
        approvalStatus: stream.approvalStatus,
        updatedAt: engagement.updatedAt,
        href: `/engagements/${engagementId}/streams/${stream.type}/process`,
      });
    }
  }

  for (const row of teleology.rows) {
    if (row.approvalStatus === "draft") {
      continue;
    }
    if (enabledTypes && !enabledTypes.has(row.streamType)) {
      continue;
    }
    const display = engagement
      ? resolveStreamDisplay(
          row.streamType,
          engagement.industry,
          engagement.valueStreams,
          engagement.valueStreamConfig,
        )
      : null;
    const functionMeta = row.functionUnit
      ? FUNCTION_UNIT_MAP[row.functionUnit]
      : null;
    items.push({
      id: `teleology:${row.id}`,
      engagementId,
      artefactType: "teleology_row",
      streamType: row.streamType,
      functionUnit: row.functionUnit,
      title: functionMeta
        ? `${functionMeta.label} teleology`
        : `${display?.shortLabel ?? row.streamType} stream teleology`,
      subtitle: `${row.goals.length} goals · ${row.gaps.length} gaps · ${row.ambitions.length} ambitions`,
      approvalStatus: row.approvalStatus,
      updatedAt: row.updatedAt,
      teleologyRowId: row.id,
      href: `/engagements/${engagementId}/teleology`,
    });
  }

  for (const comment of openComments) {
    items.push({
      id: `feedback:${comment.id}`,
      engagementId,
      artefactType: "process_feedback",
      streamType: comment.streamType,
      functionUnit: comment.functionUnit,
      title: comment.targetLabel,
      subtitle: `Comment from ${comment.authorName}`,
      approvalStatus: "open",
      updatedAt: comment.createdAt,
      commentBody: comment.body,
      targetId: comment.targetId,
      href: `/engagements/${engagementId}/streams/${comment.streamType}/process`,
    });
  }

  for (const option of acceptedOptions) {
    if (enabledTypes && !enabledTypes.has(option.streamType)) {
      continue;
    }
    items.push({
      id: `option:${option.id}`,
      engagementId,
      artefactType: "solution_option",
      streamType: option.streamType,
      functionUnit: option.functionUnit ?? undefined,
      title: option.title,
      subtitle: `Accepted ${option.optionType.replace("_", " ")} · effort ${option.effort} · impact ${option.impact}`,
      approvalStatus: consultantAcceptedStatus(),
      updatedAt: option.updatedAt,
      href: `/engagements/${engagementId}/alignment`,
    });
  }

  for (const initiative of acceptedInitiatives) {
    const firstStream = initiative.streams.find(
      (streamId) => !enabledTypes || enabledTypes.has(streamId),
    );
    if (!firstStream) {
      continue;
    }
    const spanLabel = initiative.streams
      .map((streamId) =>
        engagement
          ? resolveStreamDisplay(
              streamId,
              engagement.industry,
              engagement.valueStreams,
              engagement.valueStreamConfig,
            ).shortLabel
          : streamShortLabel(streamId),
      )
      .join(" + ");
    items.push({
      id: `initiative:${initiative.id}`,
      engagementId,
      artefactType: "initiative",
      streamType: firstStream as ValueStreamType,
      title: initiative.name,
      subtitle: `Accepted initiative spanning ${spanLabel}`,
      approvalStatus: consultantAcceptedStatus(),
      updatedAt: initiative.updatedAt,
      href: `/engagements/${engagementId}/initiatives`,
    });
  }

  const sorted = items.sort(
    (a, b) => new Date(b.updatedAt).getTime() - new Date(a.updatedAt).getTime(),
  );

  return { engagementId, items: sorted, summary: buildSummary(sorted) };
}

async function setItemStatus(
  engagementId: string,
  itemId: string,
  approvalStatus: ApprovalStatus,
): Promise<ReviewQueue | null> {
  if (itemId.startsWith("stream:")) {
    const streamType = itemId.replace("stream:", "") as ValueStreamType;
    await setStreamApproval(engagementId, streamType, approvalStatus);
    return buildQueue(engagementId);
  }
  if (itemId.startsWith("teleology:")) {
    const rowId = itemId.replace("teleology:", "");
    await teleologyService.setStatus(engagementId, rowId, approvalStatus);
    return buildQueue(engagementId);
  }
  return null;
}

/** Composes the review queue from the Postgres-backed services (streams,
 * teleology, comments); presentation labels stay client-side. */
export const reviewService = {
  getQueue(engagementId: string): Promise<ReviewQueue> {
    return buildQueue(engagementId);
  },

  approve(engagementId: string, itemId: string): Promise<ReviewQueue | null> {
    return setItemStatus(engagementId, itemId, "approved");
  },

  reject(engagementId: string, itemId: string): Promise<ReviewQueue | null> {
    return setItemStatus(engagementId, itemId, "rejected");
  },

  async submitStream(
    engagementId: string,
    streamType: ValueStreamType,
  ): Promise<ReviewQueue | null> {
    await setStreamApproval(engagementId, streamType, "in_review");
    return buildQueue(engagementId);
  },

  async resetStream(
    engagementId: string,
    streamType: ValueStreamType,
  ): Promise<ReviewQueue | null> {
    await setStreamApproval(engagementId, streamType, "draft");
    return buildQueue(engagementId);
  },

  async resolveFeedback(
    engagementId: string,
    commentId: string,
  ): Promise<ReviewQueue | null> {
    const resolved = await commentService.resolve(commentId);
    if (!resolved) {
      return null;
    }
    return buildQueue(engagementId);
  },
};
