import {
  expect,
  type APIRequestContext,
  type APIResponse,
} from "@playwright/test";
import { defaultIdentityForRole } from "../../lib/auth/session";
import type { UserRole } from "../../lib/types";

/** The headers the app sends for a role picked in the role switcher. */
export function demoIdentityHeaders(role: UserRole): Record<string, string> {
  const identity = defaultIdentityForRole(role);
  return {
    "X-OTS-User-Id": identity.id,
    "X-OTS-User-Name": identity.name,
    "X-OTS-User-Role": identity.role,
  };
}

export async function createEngagement(
  request: APIRequestContext,
  opts: {
    apiBase: string;
    headers: Record<string, string>;
    name?: string;
    client?: string;
  },
): Promise<string> {
  const response = await request.post(`${opts.apiBase}/api/v1/engagements`, {
    headers: opts.headers,
    data: {
      name: opts.name ?? `E2E ${Date.now()}`,
      client: opts.client ?? "E2E Client",
      industry: "telecom",
    },
  });
  expect(response.ok()).toBeTruthy();
  const body = (await response.json()) as { id: string };
  return body.id;
}

export interface ParticipantInput {
  userId: string;
  displayName: string;
  role: "consultant" | "stakeholder";
  functionUnits: string[];
}

/** Opens the engagement list as someone, which is how the API meets them. */
export async function signInOnce(
  request: APIRequestContext,
  opts: { apiBase: string; headers: Record<string, string> },
): Promise<void> {
  const response = await request.get(`${opts.apiBase}/api/v1/engagements`, {
    headers: opts.headers,
  });
  expect(response.status()).toBe(200);
}

/**
 * Put someone on an engagement, or change their record when `was` is given.
 *
 * Creation adds only the creator, and the membership gate (PB-047) answers 404
 * to everyone else. `people.spec.ts` does this on screen (PB-139); other specs
 * with a second person in them take this shorter way. The record is also the
 * only source of their function units: the API ignores an
 * `X-OTS-Function-Units` header (PB-048).
 *
 * `headers` must be a consultant who is already on the engagement.
 */
export async function addParticipant(
  request: APIRequestContext,
  opts: {
    apiBase: string;
    headers: Record<string, string>;
    engagementId: string;
    participant: ParticipantInput;
    was?: ParticipantInput;
  },
): Promise<void> {
  const { userId, displayName, role } = opts.participant;
  const url = `${opts.apiBase}/api/v1/engagements/${opts.engagementId}/participants`;
  const send = (): Promise<APIResponse> =>
    opts.was
      ? request.put(`${url}/${userId}`, {
          headers: opts.headers,
          data: { ...opts.participant, expected: opts.was },
        })
      : request.post(url, { headers: opts.headers, data: opts.participant });
  let response = await send();
  if (
    response.status() === 409 &&
    (await response.text()).includes("has not signed in yet")
  ) {
    await signInOnce(request, {
      apiBase: opts.apiBase,
      headers: {
        "X-OTS-User-Id": userId,
        "X-OTS-User-Name": displayName,
        "X-OTS-User-Role": role,
      },
    });
    response = await send();
  }
  expect(
    response.status(),
    `storing ${userId}: ${await response.text()}`,
  ).toBe(200);
  const body = (await response.json()) as { participants: ParticipantInput[] };
  expect(body.participants.filter((item) => item.userId === userId)).toEqual([
    opts.participant,
  ]);
}

/**
 * Delete an engagement as someone on it. The status is asserted because the
 * gate answers a non-participant's delete with 404, and a cleanup nobody reads
 * leaves the engagement on a shared database.
 */
export async function deleteEngagement(
  request: APIRequestContext,
  opts: {
    apiBase: string;
    headers: Record<string, string>;
    engagementId: string;
  },
): Promise<void> {
  const response = await request.delete(
    `${opts.apiBase}/api/v1/engagements/${opts.engagementId}`,
    { headers: opts.headers },
  );
  expect(
    response.status(),
    `deleting ${opts.engagementId}: ${await response.text()}`,
  ).toBe(204);
}
