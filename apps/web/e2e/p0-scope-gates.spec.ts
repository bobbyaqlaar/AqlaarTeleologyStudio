import { expect, test } from "@playwright/test";
import { addParticipant, createEngagement } from "./lib/api";
import { endpoint } from "../lib/config/endpoints";

/**
 * P0 scope gates: teleology status, comments resolve, engagement delete,
 * process-model mutations, connector mapping, solution accept.
 * Requires API on :8000 (Postgres).
 */

const API = endpoint("profiles.e2e.api");

const consultant = {
  "X-OTS-User-Id": "user-consultant-1",
  "X-OTS-User-Name": "Alex Morgan",
  "X-OTS-User-Role": "consultant",
};

const stakeholderFinance = {
  "X-OTS-User-Id": "user-stakeholder-1",
  "X-OTS-User-Name": "Jordan Lee",
  "X-OTS-User-Role": "stakeholder",
};

test("P0 API scope gates return 403 for stakeholders", async ({ request }) => {
  const engagementId = await createEngagement(request, {
    apiBase: API,
    headers: { ...consultant, "Content-Type": "application/json" },
    name: `P0 Gates ${Date.now()}`,
    client: "P0 Client",
  });
  // On the engagement, scoped to finance. A stakeholder who is not on it gets
  // 404 from the membership gate and never reaches the scope checks below.
  await addParticipant(request, {
    apiBase: API,
    headers: consultant,
    engagementId,
    participant: {
      userId: stakeholderFinance["X-OTS-User-Id"],
      displayName: stakeholderFinance["X-OTS-User-Name"],
      role: "stakeholder",
      functionUnits: ["finance"],
    },
  });

  // Teleology: out-of-scope status change
  const rowRes = await request.post(
    `${API}/api/v1/teleology/${engagementId}/rows`,
    {
      headers: { ...consultant, "Content-Type": "application/json" },
      data: {
        streamType: "o2c",
        functionUnit: "sales",
        goals: ["P0 goal"],
        gaps: [],
        ambitions: [],
      },
    },
  );
  expect(rowRes.ok()).toBeTruthy();
  const row = (await rowRes.json()) as { id: string };
  const statusDeny = await request.post(
    `${API}/api/v1/teleology/${engagementId}/rows/${row.id}/status`,
    {
      headers: { ...stakeholderFinance, "Content-Type": "application/json" },
      data: { approvalStatus: "in_review" },
    },
  );
  expect(statusDeny.status()).toBe(403);

  // Comments: identity from ActorDep; resolve consultant-only
  const commentRes = await request.post(`${API}/api/v1/comments`, {
    headers: { ...stakeholderFinance, "Content-Type": "application/json" },
    data: {
      engagementId,
      streamType: "o2c",
      authorId: "spoofed-id",
      authorName: "Spoofed Name",
      role: "consultant",
      targetType: "bpmn_element",
      targetId: "Task_1",
      targetLabel: "Task",
      body: "P0 comment",
    },
  });
  expect(commentRes.ok()).toBeTruthy();
  const comment = (await commentRes.json()) as {
    id: string;
    authorId: string;
    authorName: string;
    role: string;
  };
  expect(comment.authorId).toBe("user-stakeholder-1");
  expect(comment.authorName).toBe("Jordan Lee");
  expect(comment.role).toBe("stakeholder");

  const resolveDeny = await request.post(
    `${API}/api/v1/comments/${comment.id}/resolve`,
    { headers: stakeholderFinance },
  );
  expect(resolveDeny.status()).toBe(403);

  // Process-model mutation
  const actorDeny = await request.post(`${API}/api/v1/process-model/actors`, {
    headers: { ...stakeholderFinance, "Content-Type": "application/json" },
    data: {
      name: "Blocked Actor",
      kind: "human",
      functionUnit: "sales",
      engagementId,
    },
  });
  expect(actorDeny.status()).toBe(403);

  // Connector mapping
  const mapDeny = await request.patch(
    `${API}/api/v1/connectors/${engagementId}/mappings/map-fake`,
    {
      headers: { ...stakeholderFinance, "Content-Type": "application/json" },
      data: { sourceField: "x" },
    },
  );
  expect(mapDeny.status()).toBe(403);

  // Solution option status
  const solDeny = await request.post(
    `${API}/api/v1/solutions/${engagementId}/options/opt-fake/status`,
    {
      headers: { ...stakeholderFinance, "Content-Type": "application/json" },
      data: { status: "accepted" },
    },
  );
  expect(solDeny.status()).toBe(403);

  // Engagement delete
  const delDeny = await request.delete(
    `${API}/api/v1/engagements/${engagementId}`,
    { headers: stakeholderFinance },
  );
  expect(delDeny.status()).toBe(403);

  // Cleanup as consultant
  const delOk = await request.delete(
    `${API}/api/v1/engagements/${engagementId}`,
    { headers: consultant },
  );
  expect(delOk.status()).toBe(204);
});
