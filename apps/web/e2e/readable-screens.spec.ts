import { expect, test, type Page } from "@playwright/test";
import {
  addParticipant,
  createEngagement,
  deleteEngagement,
  demoIdentityHeaders,
} from "./lib/api";
import { defaultIdentityForRole } from "../lib/auth/session";
import { endpoint } from "../lib/config/endpoints";
import { BASELINE_LOAD } from "../lib/testing/budgets";

/** PB-170, PB-173: measured where only a browser knows the answer. */

const API = endpoint("profiles.e2e.api");
const consultant = demoIdentityHeaders("consultant");
/** WCAG 2, 1.4.3, for text; lines need less (1.4.11) and are held to the same. */
const READABLE = 4.5;

let engagementId: string;

test.beforeEach(async ({ request }) => {
  engagementId = await createEngagement(request, {
    apiBase: API,
    headers: consultant,
  });
});

test.afterEach(async ({ request }) => {
  await deleteEngagement(request, {
    apiBase: API,
    headers: consultant,
    engagementId,
  });
});

interface RowBoxes {
  /** Between the first column's right edge and the pinned column's left. */
  gap: number;
  /** How far the pinned column reaches over the column after it. */
  over: number;
}

/** One entry per table row that shows the pinned column and one after it. */
async function rowBoxes(page: Page, scrolled: boolean): Promise<RowBoxes[]> {
  return page
    .locator('[data-slot="vertical-process-matrix"]')
    .evaluate((matrix, toEnd) => {
      matrix.scrollLeft = toEnd ? matrix.scrollWidth : 0;
      return [...matrix.querySelectorAll("tr")].map((row) => {
        const [first, pinned, next] = [...row.children].map((cell) =>
          cell.getBoundingClientRect(),
        );
        return {
          gap: pinned.left - first.right,
          over: pinned.right - next.left,
        };
      });
    }, scrolled);
}

test("Step 1: the pinned column sits beside the first and covers nothing", async ({
  page,
}) => {
  await page.goto(`/engagements/${engagementId}/streams`);
  await expect(
    page.locator('[data-slot="vertical-process-matrix"] tbody tr').first(),
  ).toBeVisible();

  for (const width of [760, 1024, 1440, 1920]) {
    await page.setViewportSize({ width, height: 900 });
    const start = await rowBoxes(page, false);
    expect(start.length).toBeGreaterThan(5);
    for (const { gap, over } of start) {
      expect(Math.abs(gap), `gap at ${width}`).toBeLessThanOrEqual(1);
      expect(over, `overlap at ${width}`).toBeLessThanOrEqual(1);
    }
    for (const { gap } of await rowBoxes(page, true)) {
      expect(Math.abs(gap), `gap at ${width}, scrolled`).toBeLessThanOrEqual(1);
    }
  }
});

/** The lowest contrast of the diagram's lines and of its text with the canvas. */
async function diagramContrast(
  page: Page,
): Promise<{ lines: number; texts: number; lowest: number }> {
  return page.locator(".djs-container").evaluate((container) => {
    const pixel = document.createElement("canvas").getContext("2d", {
      willReadFrequently: true,
    })!;
    // The browser may answer in any colour space, so it converts them itself.
    const luminance = (colour: string): number => {
      pixel.clearRect(0, 0, 1, 1);
      pixel.fillStyle = colour;
      pixel.fillRect(0, 0, 1, 1);
      const [r, g, b] = [...pixel.getImageData(0, 0, 1, 1).data].map((byte) => {
        const part = byte / 255;
        return part <= 0.04045 ? part / 12.92 : ((part + 0.055) / 1.055) ** 2.4;
      });
      return 0.2126 * r + 0.7152 * g + 0.0722 * b;
    };
    const opaque = (colour: string): boolean =>
      colour !== "transparent" && !/(?:, 0\)|\/ 0\))$/.test(colour);
    let behind: Element | null = container;
    while (behind && !opaque(getComputedStyle(behind).backgroundColor)) {
      behind = behind.parentElement;
    }
    const canvas = luminance(getComputedStyle(behind!).backgroundColor);
    const contrast = (colour: string): number => {
      const [low, high] = [luminance(colour), canvas].sort((a, b) => a - b);
      return (high + 0.05) / (low + 0.05);
    };
    const lines = [
      ...container.querySelectorAll(".djs-connection .djs-visual path"),
    ].map((line) => contrast(getComputedStyle(line).stroke));
    const texts = [...container.querySelectorAll(".djs-visual text")].map(
      (text) => contrast(getComputedStyle(text).fill),
    );
    return {
      lines: lines.length,
      texts: texts.length,
      lowest: Math.min(...lines, ...texts),
    };
  });
}

for (const theme of ["light", "dark"] as const) {
  test(`a diagram can be read in ${theme} mode, to edit and to view`, async ({
    page,
    request,
  }) => {
    const loaded = await request.post(
      `${API}/api/v1/engagements/${engagementId}/streams/o2c/load-baseline`,
      { headers: consultant },
    );
    expect(loaded.ok()).toBeTruthy();
    const { id, name } = defaultIdentityForRole("stakeholder");
    await addParticipant(request, {
      apiBase: API,
      headers: consultant,
      engagementId,
      participant: {
        userId: id,
        displayName: name,
        role: "stakeholder",
        functionUnits: [],
      },
    });
    await page.addInitScript(
      (name) => localStorage.setItem("theme", name),
      theme,
    );
    await page.goto(`/engagements/${engagementId}/streams/o2c/process`);
    await expect(page.locator("html")).toHaveClass(new RegExp(`\\b${theme}\\b`));

    const readable = async (): Promise<void> => {
      await expect(page.locator(".djs-connection").first()).toBeAttached({
        timeout: BASELINE_LOAD,
      });
      const measured = await diagramContrast(page);
      expect(measured.lines).toBeGreaterThan(5);
      expect(measured.texts).toBeGreaterThan(5);
      expect(measured.lowest).toBeGreaterThanOrEqual(READABLE);
    };

    await page.getByRole("button", { name: "BPMN diagram" }).click();
    await expect(page.getByText("Read-only view")).toHaveCount(0);
    await readable();

    await page.getByRole("button", { name: "consultant", exact: true }).click();
    await page.getByRole("menuitemradio", { name: "stakeholder" }).click();
    await expect(page.getByText("Read-only view")).toBeVisible();
    await readable();
  });
}
