import {
  expect,
  test,
  type APIRequestContext,
  type Locator,
  type Page,
} from "@playwright/test";
import {
  addParticipant,
  createEngagement,
  deleteEngagement,
  demoIdentityHeaders,
} from "./lib/api";
import { endpoint } from "../lib/config/endpoints";
import { ORG_THEMES } from "../lib/constants/org-themes";
import { API_WRITE, UI_SETTLE } from "../lib/testing/budgets";
import type { ClientPurpose, Initiative, TeleologyMatrix } from "../lib/types";

/** PB-109: the seven business values, and the client's own purpose. */

const API = endpoint("profiles.e2e.api");
const consultant = demoIdentityHeaders("consultant");
const stakeholder = demoIdentityHeaders("stakeholder");
/** WCAG 2, 1.4.3, for text. */
const READABLE = 4.5;
const NOTHING_SAID = Object.fromEntries(ORG_THEMES.map(({ id }) => [id, []]));

// A click on something that is not there would use up the whole test.
test.use({ actionTimeout: UI_SETTLE });

let engagementId: string;

test.beforeEach(async ({ request }) => {
  engagementId = await createEngagement(request, {
    apiBase: API,
    headers: consultant,
    name: `Business values ${Date.now()}`,
  });
});

test.afterEach(async ({ request }) => {
  await deleteEngagement(request, {
    apiBase: API,
    headers: consultant,
    engagementId,
  });
});

const purposeUrl = () => `${API}/api/v1/verdicts/${engagementId}/purpose`;
const section = (page: Page) =>
  page.getByRole("region", { name: "The client's purpose" });
const dialog = (page: Page) =>
  page.getByRole("dialog", { name: "The client's purpose" });
const editPurpose = (page: Page) =>
  page.getByRole("button", { name: "Edit purpose" });

async function stored(
  request: APIRequestContext,
): Promise<ClientPurpose | null> {
  const reply = await request.get(purposeUrl(), { headers: consultant });
  expect(reply.status()).toBe(200);
  return (await reply.json()) as ClientPurpose | null;
}

async function write(
  request: APIRequestContext,
  statement: string,
  ambitions: Partial<ClientPurpose["ambitions"]> = {},
): Promise<void> {
  const reply = await request.put(purposeUrl(), {
    headers: consultant,
    data: {
      statement,
      ambitions,
      expectedUpdatedAt: (await stored(request))?.updatedAt ?? null,
    },
  });
  expect(reply.status()).toBe(200);
}

async function openTargetState(page: Page): Promise<void> {
  await page.goto(`/engagements/${engagementId}/teleology`);
  await expect(section(page)).toBeVisible();
}

/** It ends inside the window. The page scrolls in a box of its own. */
async function fits(item: Locator): Promise<void> {
  expect(
    await item.evaluate(
      (element) => element.getBoundingClientRect().right - window.innerWidth,
    ),
  ).toBeLessThanOrEqual(0);
}

test("a consultant writes the client's purpose, beside an unsaved goal", async ({
  page,
  request,
}) => {
  await openTargetState(page);
  await expect(section(page)).toContainText("Nobody has written it yet.");
  // It is the first thing on the page.
  const top = async (item: Locator): Promise<number> =>
    (await item.boundingBox())!.y;
  const draft = page.getByRole("button", { name: "Draft with AI" });
  await expect(draft).toBeVisible();
  expect(await top(section(page))).toBeLessThan(await top(draft));

  // Typed in the goal editor, and saved by nobody yet.
  await page.getByPlaceholder("Add gap…").fill("Two intakes");
  await page.getByPlaceholder("Add gap…").press("Enter");
  const gap = page.getByRole("button", { name: "Remove Two intakes" });
  await expect(gap).toBeVisible();

  await editPurpose(page).click();
  await dialog(page).getByRole("button", { name: "Save purpose" }).click();
  await expect(dialog(page).getByText("Write the purpose first.")).toBeVisible();
  await dialog(page)
    .getByLabel("Purpose", { exact: true })
    .fill("  Warm homes for everyone.  ");
  await dialog(page)
    .getByLabel("Enterprise risk management")
    .fill("Quantum-safe systems\n\n  No outage in winter  ");
  await page.mouse.click(5, 300); // beside the dialog
  await dialog(page).getByRole("button", { name: "Save purpose" }).click();

  await expect(section(page).getByText("The purpose was saved.")).toBeVisible({
    timeout: API_WRITE,
  });
  await expect(dialog(page)).toBeHidden();
  await expect(section(page)).toContainText("Warm homes for everyone.");
  // Only the value that something was said about.
  await expect(section(page).getByRole("term")).toHaveText([
    "Enterprise risk management",
  ]);
  await expect(section(page).getByRole("definition")).toHaveText([
    "Quantum-safe systems",
    "No outage in winter",
  ]);
  await expect(section(page)).toContainText(
    `Last changed by ${consultant["X-OTS-User-Name"]}`,
  );
  expect(await stored(request)).toMatchObject({
    statement: "Warm homes for everyone.",
    ambitions: {
      ...NOTHING_SAID,
      risk: ["Quantum-safe systems", "No outage in winter"],
    },
  });

  // The goal is still being edited, and nothing of it was saved.
  await expect(gap).toBeVisible();
  const goals = await request.get(`${API}/api/v1/teleology/${engagementId}`, {
    headers: consultant,
  });
  const { rows } = (await goals.json()) as TeleologyMatrix;
  expect(rows.flatMap((row) => row.gaps)).toEqual([]);

  await page.reload();
  await expect(section(page)).toContainText("No outage in winter");
});

test("a change made by someone else is not written over", async ({
  page,
  request,
}) => {
  await write(request, "The first wording.");
  await openTargetState(page);
  await editPurpose(page).click();
  await write(request, "Somebody else's wording.", { brand: ["Trusted"] });
  await dialog(page).getByLabel("Purpose", { exact: true }).fill("Mine.");
  await dialog(page).getByRole("button", { name: "Save purpose" }).click();
  await expect(
    dialog(page).getByText(/changed the purpose since you opened it/),
  ).toBeInViewport({ ratio: 1, timeout: API_WRITE });
  // What was typed is still there, and pressing again does not get past it.
  await expect(dialog(page).getByLabel("Purpose", { exact: true })).toHaveValue(
    "Mine.",
  );
  await Promise.all([
    page.waitForResponse((answer) => answer.status() === 409, {
      timeout: API_WRITE,
    }),
    dialog(page).getByRole("button", { name: "Save purpose" }).click(),
  ]);
  expect((await stored(request))?.statement).toBe("Somebody else's wording.");
  const cancel = dialog(page).getByRole("button", { name: "Cancel" });
  await cancel.click();
  await expect(section(page)).toContainText("Somebody else's wording.");

  await editPurpose(page).click();
  await expect(dialog(page).getByLabel("Brand enhancement")).toHaveValue(
    "Trusted",
  );
  await dialog(page).getByLabel("Purpose", { exact: true }).fill("Agreed.");
  await dialog(page).getByRole("button", { name: "Save purpose" }).click();
  await expect(section(page)).toContainText("Agreed.", { timeout: API_WRITE });
});

test("a failed read is said, and can be tried again", async ({
  page,
  request,
}) => {
  await write(request, "Warm homes for everyone.");
  await page.route("**/verdicts/*/purpose", (route) =>
    route.fulfill({ status: 500, json: { detail: "disk full" } }),
  );
  await openTargetState(page);
  await expect(section(page)).toContainText("could not be read");
  await expect(editPurpose(page)).toHaveCount(0);
  // The goals do not wait for it.
  await expect(page.getByPlaceholder("Add gap…")).toBeVisible();
  await page.unroute("**/verdicts/*/purpose");
  await section(page).getByRole("button", { name: "Retry" }).click();
  await expect(section(page)).toContainText("Warm homes for everyone.");

  // A save that gets no answer keeps what was typed.
  await editPurpose(page).click();
  await dialog(page).getByLabel("Purpose", { exact: true }).fill("Mine.");
  await page.route("**/verdicts/*/purpose", (route) =>
    route.request().method() === "PUT" ? route.abort() : route.continue(),
  );
  await dialog(page).getByRole("button", { name: "Save purpose" }).click();
  await expect(
    dialog(page).getByText(/may not have been saved.*look at the purpose/),
  ).toBeInViewport({ ratio: 1, timeout: API_WRITE });
  await expect(dialog(page).getByLabel("Purpose", { exact: true })).toHaveValue(
    "Mine.",
  );
});

test("a stakeholder reads it, and typed markup is only text", async ({
  page,
  request,
}) => {
  const { "X-OTS-User-Id": userId, "X-OTS-User-Name": displayName } =
    stakeholder;
  await addParticipant(request, {
    apiBase: API,
    headers: consultant,
    engagementId,
    participant: {
      userId,
      displayName,
      role: "stakeholder",
      functionUnits: ["sales"],
    },
  });
  const markup = `<img src=x onerror="document.title='run'"> <b>bold</b>`;
  const arabic = "منازل دافئة للجميع.";
  await write(request, markup, { ix: [arabic, "x".repeat(500)] });
  await page.setViewportSize({ width: 375, height: 700 });
  await openTargetState(page);
  await expect(section(page)).toContainText(markup);
  await expect(section(page).locator("img, b")).toHaveCount(0);
  expect(await page.title()).not.toBe("run");
  const line = section(page).getByText(arabic);
  expect(
    await line.evaluate((element) => getComputedStyle(element).direction),
  ).toBe("rtl");
  // A line without a space is broken, not cut off.
  expect(
    await section(page).evaluate(
      (element) => element.scrollWidth - element.clientWidth,
    ),
  ).toBeLessThanOrEqual(0);

  await page.setViewportSize({ width: 1280, height: 720 });
  await expect(editPurpose(page)).toBeVisible();
  await page.getByRole("button", { name: "consultant", exact: true }).click();
  await page.getByRole("menuitemradio", { name: "stakeholder" }).click();
  await expect(editPurpose(page)).toHaveCount(0);
  // Read as the stakeholder too: a reload would go back to the consultant.
  await page.getByRole("link", { name: "Continue to Gap Analysis" }).click();
  await expect(page).toHaveURL(/\/alignment$/);
  await Promise.all([
    page.waitForRequest(
      (ask) =>
        ask.url().endsWith("/purpose") &&
        ask.headers()["x-ots-user-role"] === "stakeholder",
      { timeout: UI_SETTLE },
    ),
    page.goBack(),
  ]);
  await expect(section(page)).toContainText(markup);
  await expect(editPurpose(page)).toHaveCount(0);
});

test("an initiative with no business value says so, and is not held up", async ({
  page,
  request,
}) => {
  await page.goto(`/engagements/${engagementId}/initiatives`);
  await page.getByRole("button", { name: "New initiative" }).click();
  const form = page.getByRole("form", { name: "New initiative" });
  const reminder = form.getByText(/^No business value named/);
  await expect(reminder).toBeVisible();
  const values = form.getByRole("group", { name: "Business values" });
  await expect(
    values.getByRole("group", { name: "Internal" }).getByRole("textbox"),
  ).toHaveCount(3);
  await form.getByLabel("Brand enhancement").fill("Known for care");
  await expect(reminder).toHaveCount(0);
  await form.getByLabel("Brand enhancement").fill(" ");
  await expect(reminder).toBeVisible();
  await form.getByLabel("Name", { exact: true }).fill("One claims desk");
  await form.getByRole("button", { name: "Save initiative" }).click();
  await expect(page.getByText("Saved “One claims desk”.")).toBeVisible({
    timeout: API_WRITE,
  });
  const onTheCard = page.getByText("No business value named", { exact: true });
  await expect(onTheCard).toBeVisible();

  await page.getByRole("button", { name: "Accept", exact: true }).click();
  const list = async (): Promise<unknown[]> => {
    const reply = await request.get(
      `${API}/api/v1/solutions/${engagementId}/initiatives`,
      { headers: consultant },
    );
    return ((await reply.json()) as Initiative[]).map((item) => [
      item.status,
      item.orgImpact,
    ]);
  };
  await expect.poll(list, { timeout: API_WRITE }).toEqual([["accepted", {}]]);
  await expect(onTheCard).toBeVisible();
});

/** The contrast of some text with what is painted behind it. */
function contrast(text: Locator): Promise<number> {
  return text.evaluate((element) => {
    const pixel = document.createElement("canvas").getContext("2d", {
      willReadFrequently: true,
    })!;
    // Painted from the page's own colour up, so a see-through tint counts.
    const layers: string[] = [];
    for (let at: Element | null = element; at; at = at.parentElement) {
      layers.unshift(getComputedStyle(at).backgroundColor);
    }
    const luminance = (colours: string[]): number => {
      for (const colour of colours) {
        pixel.fillStyle = colour;
        pixel.fillRect(0, 0, 1, 1);
      }
      const [r, g, b] = [...pixel.getImageData(0, 0, 1, 1).data].map((byte) => {
        const part = byte / 255;
        return part <= 0.04045 ? part / 12.92 : ((part + 0.055) / 1.055) ** 2.4;
      });
      return 0.2126 * r + 0.7152 * g + 0.0722 * b;
    };
    const behind = luminance(layers);
    const ink = luminance([...layers, getComputedStyle(element).color]);
    return (
      (Math.max(behind, ink) + 0.05) / (Math.min(behind, ink) + 0.05)
    );
  });
}

for (const theme of ["light", "dark"] as const) {
  test(`all seven values can be read in ${theme} mode`, async ({
    page,
    request,
  }) => {
    const created = await request.post(
      `${API}/api/v1/teleology/${engagementId}/rows`,
      {
        headers: consultant,
        data: { streamType: "o2c", functionUnit: "sales" },
      },
    );
    expect(created.ok(), await created.text()).toBeTruthy();
    const row = (await created.json()) as { id: string };
    const ambitions = Object.fromEntries(
      ORG_THEMES.map(({ id, label }) => [id, [`An ambition for ${label}`]]),
    );
    const changed = await request.patch(
      `${API}/api/v1/teleology/${engagementId}/rows/${row.id}`,
      { headers: consultant, data: { orgAmbitions: ambitions } },
    );
    expect(changed.ok(), await changed.text()).toBeTruthy();
    await write(request, "Warm homes for everyone.", ambitions);
    await page.addInitScript(
      (name) => localStorage.setItem("theme", name),
      theme,
    );

    for (const width of [1280, 1600]) {
      await page.setViewportSize({ width, height: 900 });
      await openTargetState(page);
      await expect(page.locator("html")).toHaveClass(
        new RegExp(`\\b${theme}\\b`),
      );
      await expect(section(page).getByRole("term")).toHaveCount(7);
      for (const { shortLabel } of ORG_THEMES) {
        const badge = page.getByText(`${shortLabel} · 1`, { exact: true });
        await expect(badge).toBeVisible();
        expect(
          await contrast(badge),
          `${shortLabel} at ${width}`,
        ).toBeGreaterThanOrEqual(READABLE);
      }
      await fits(section(page));

      await page.goto(`/engagements/${engagementId}/alignment`);
      const internal = page.getByRole("columnheader", { name: "Internal" });
      await expect(internal).toBeVisible();
      // The three stand under their heading.
      const [over, ...under] = await Promise.all(
        [
          internal,
          ...["Experience", "Risk", "Brand"].map((name) =>
            page.getByRole("columnheader", { name, exact: true }),
          ),
        ].map((cell) => cell.boundingBox()),
      );
      for (const box of under) {
        expect(box!.x).toBeGreaterThanOrEqual(over!.x - 1);
        expect(box!.x + box!.width).toBeLessThanOrEqual(
          over!.x + over!.width + 1,
        );
        expect(box!.y).toBeGreaterThan(over!.y);
      }
      await fits(page.getByRole("table"));
    }
  });
}
