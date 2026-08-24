import { expect, type APIRequestContext } from "@playwright/test";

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
