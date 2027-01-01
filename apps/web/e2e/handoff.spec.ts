import { readFile } from "node:fs/promises";
import { expect, test, type Page } from "@playwright/test";
import {
  addParticipant,
  createEngagement,
  deleteEngagement,
  demoIdentityHeaders,
} from "./lib/api";
import { endpoint } from "../lib/config/endpoints";
import { API_WRITE, UI_SETTLE } from "../lib/testing/budgets";
import type { Engagement, Initiative, TeleologyMatrix } from "../lib/types";

/** PB-105: step 7 says when the work is signed off, and hands over two files. */

const API = `${endpoint("profiles.e2e.api")}/api/v1`;
const consultant = demoIdentityHeaders("consultant");

let engagementId: string;

test.beforeEach(async ({ request }) => {
  engagementId = await createEngagement(request, {
    apiBase: endpoint("profiles.e2e.api"),
    headers: consultant,
    name: `Handoff ${Date.now()}`,
  });
});

test.afterEach(async ({ request }) => {
  await deleteEngagement(request, {
    apiBase: endpoint("profiles.e2e.api"),
    headers: consultant,
    engagementId,
  });
});

async function downloaded(page: Page, name: string): Promise<Buffer> {
  const [download] = await Promise.all([
    page.waitForEvent("download", { timeout: API_WRITE }),
    page.getByRole("button", { name }).click(),
  ]);
  return readFile(await download.path());
}

test("the last approval signs the work off, and both files hold what was agreed", async ({
  page,
  request,
}) => {
  const send = async <T>(
    verb: "get" | "post" | "patch",
    path: string,
    data?: object,
  ): Promise<T> => {
    const reply = await request[verb](`${API}${path}`, {
      headers: consultant,
      data,
    });
    expect(reply.status(), path).toBe(200);
    return (await reply.json()) as T;
  };
  const { valueStreams } = await send<Engagement>(
    "get",
    `/engagements/${engagementId}`,
  );
  expect(valueStreams.filter((s) => s.baselineLoaded).length).toBeGreaterThan(1);
  for (const { type } of valueStreams) {
    await send("patch", `/engagements/${engagementId}/streams/${type}/approval`, {
      approvalStatus: type === "o2c" ? "in_review" : "approved",
    });
  }
  const { rows } = await send<TeleologyMatrix>("get", `/teleology/${engagementId}`);
  const row = rows.find((r) => r.streamType === "o2c" && !r.functionUnit);
  await send("patch", `/teleology/${engagementId}/rows/${row?.id}`, {
    goals: ["Ship in three days"],
    gaps: ["No live stock"],
  });
  await send("post", `/teleology/${engagementId}/rows/${row?.id}/status`, {
    approvalStatus: "approved",
  });
  const initiatives = `/solutions/${engagementId}/initiatives`;
  const made = await send<Initiative>("post", initiatives, {
    name: "One stock view",
    streams: ["o2c"],
    applications: [
      { applicationId: "sap-erp", effect: "changes", note: "Stock lists" },
    ],
  });
  await send("post", `${initiatives}/${made.id}/status`, { status: "accepted" });
  await addParticipant(request, {
    apiBase: endpoint("profiles.e2e.api"),
    headers: consultant,
    engagementId,
    participant: {
      userId: demoIdentityHeaders("stakeholder")["X-OTS-User-Id"],
      displayName: "Stakeholder",
      role: "stakeholder",
      functionUnits: ["sales"],
    },
  });

  // The old address still leads here.
  await page.goto(`/engagements/${engagementId}/review`);
  await expect(page).toHaveURL(/\/handoff$/);
  await expect(
    page.getByRole("heading", { name: "Sign-Off & Handoff" }),
  ).toBeVisible();
  const card = page.getByRole("region", { name: "Handoff" });
  await expect(card).toContainText(
    "Not signed off. Still to approve: Order to Cash (in review).",
  );
  await expect(card).toContainText("1 approved target with its gaps, 1 accepted initiative");
  const done = page
    .locator('ol[aria-label="Engagement progress"] > li')
    .filter({ has: page.locator("svg.lucide-check") });
  await expect(done.filter({ hasText: "Sign-Off" })).toHaveCount(0);

  await page.getByRole("button", { name: "consultant", exact: true }).click();
  await page.getByRole("menuitemradio", { name: "stakeholder" }).click();
  await page.keyboard.press("Escape");
  await expect(page.locator("[data-base-ui-inert]")).toHaveCount(0);
  await page
    .locator("tbody tr")
    .filter({ hasText: "Process map" })
    .filter({ hasText: "Order to Cash" })
    .getByRole("button", { name: "Approve" })
    .click();

  // Without a reload, on the card and in the stepper.
  await expect(card).toContainText(
    "Signed off. Every process in scope is approved.",
    { timeout: API_WRITE },
  );
  await expect(card).not.toContainText("marked as a draft");
  await expect(done.filter({ hasText: "Sign-Off" })).toHaveCount(1, {
    timeout: UI_SETTLE,
  });

  const pack = await downloaded(page, "Download document pack");
  expect(pack.subarray(0, 5).toString("latin1")).toBe("%PDF-");
  await expect(card.getByRole("status")).toHaveText("Document pack downloaded.");
  const sheet = (await downloaded(page, "Download initiatives")).toString("utf8");
  expect(sheet.trim().split("\r\n")).toHaveLength(2);
  expect(sheet).toContain("One stock view");
  expect(sheet).toContain("Combines options,Replaces,Changes,");
  expect(sheet).toContain("SAP S/4HANA (Stock lists)");
  await expect(card.getByRole("status")).toHaveText("Initiatives downloaded.");
});

test("a download that fails says so beside its button and can be tried again", async ({
  page,
}) => {
  await page.route("**/initiatives.csv", (route) =>
    route.fulfill({
      status: 500,
      contentType: "application/json",
      body: JSON.stringify({ detail: "The file could not be made." }),
    }),
  );
  await page.goto(`/engagements/${engagementId}/handoff`);
  // It arrives by itself and pushes the page down, also after a click.
  await expect(page.getByRole("list", { name: "Engagement progress" })).toBeVisible({
    timeout: UI_SETTLE,
  });
  const card = page.getByRole("region", { name: "Handoff" });
  await card.getByRole("button", { name: "Download initiatives" }).click();
  await expect(card.getByRole("status")).toHaveText(/could not be made/);
  await expect(card.getByRole("status")).toBeInViewport({ ratio: 1 });
  await page.unroute("**/initiatives.csv");
  await downloaded(page, "Download initiatives");
  await expect(card.getByRole("status")).toHaveText("Initiatives downloaded.");
});
