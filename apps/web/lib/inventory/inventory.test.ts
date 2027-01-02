import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";

import { ApplicationPicker } from "@/components/inventory/application-picker";
import { ApplicationTagPanel } from "@/components/inventory/application-tag-panel";
import { BackendApiError } from "@/lib/api/backend";
import type { Application, Platform, PlatformFacts } from "@/lib/types";
import {
  afterFailedRead,
  ageText,
  applicationName,
  askChoices,
  changedFacts,
  EARLIEST_DATE,
  type InventoryView,
  localDay,
  NAME_LENGTH,
  NOTHING_KNOWN,
  originText,
  ownerText,
  platformText,
  stillOffered,
  tagFailure,
  withPrimary,
} from "./inventory";

const platform = (id: string, name: string): Platform => ({
  ...NOTHING_KNOWN,
  id,
  name,
  updatedAt: "v1",
});
const app = (id: string, name: string): Application => ({
  ...platform(id, name),
  platformIds: [],
});
const crm = { id: "salesforce", name: "Salesforce", category: "CRM" };
const list: InventoryView = {
  kind: "ok",
  applications: [app("app-1", "Policy Admin")],
  platforms: [platform("plat-1", "AWS")],
  suggestions: [crm],
};

// Written by hand, not from the code: what a person counts on a calendar.
const AGES: [string | null, boolean, string, string][] = [
  ["2009-03-14", false, "2027-01-01", "In use since 14 Mar 2009 (17 years)"],
  ["2009-03-14", false, "2026-03-13", "In use since 14 Mar 2009 (16 years)"],
  ["2009-03-14", false, "2026-03-14", "In use since 14 Mar 2009 (17 years)"],
  ["2025-12-31", false, "2026-12-31", "In use since 31 Dec 2025 (1 year)"],
  ["2026-01-02", false, "2027-01-01", "In use since 2 Jan 2026 (less than a year)"],
  ["2027-01-01", false, "2027-01-01", "In use since 1 Jan 2027 (less than a year)"],
  // It can be tomorrow where the person who typed it is.
  ["2027-01-02", false, "2027-01-01", "In use since 2 Jan 2027 (less than a year)"],
  // A leap day has its anniversary on 1 March in other years.
  ["2012-02-29", false, "2013-02-28", "In use since 29 Feb 2012 (less than a year)"],
  ["2012-02-29", false, "2013-03-01", "In use since 29 Feb 2012 (1 year)"],
  ["2012-02-29", false, "2016-02-29", "In use since 29 Feb 2012 (4 years)"],
  // Approximate: no day and no month, because nobody is sure of them.
  ["2009-03-14", true, "2027-01-01", "In use since about 2009 (about 17 years)"],
  ["2025-06-01", true, "2026-07-01", "In use since about 2025 (about 1 year)"],
  ["2026-06-01", true, "2027-01-01", "In use since about 2026 (less than a year)"],
  [null, false, "2027-01-01", "In use since: not known"],
];

test("an age is as exact as what was recorded, and no more", () => {
  for (const [inUseSince, inUseSinceApproximate, today, said] of AGES) {
    const facts = { ...NOTHING_KNOWN, inUseSince, inUseSinceApproximate };
    assert.equal(ageText(facts, today), said, `${inUseSince} on ${today}`);
  }
});

test("a fact that nobody gave reads as not known", () => {
  const label = (id: string): string => (id === "fin" ? "Finance" : id);
  const owner = (
    ownerFunction: string | null,
    ownerContact: string | null,
  ): string => ownerText({ ...NOTHING_KNOWN, ownerFunction, ownerContact }, label);
  assert.equal(owner(null, null), "Owner: not known");
  assert.equal(owner("fin", null), "Owner: Finance");
  assert.equal(owner(null, "J. Smith"), "Owner: J. Smith");
  assert.equal(owner("fin", "J. Smith"), "Owner: Finance · J. Smith");
  const origin = (value: "bought" | "built" | null): string =>
    originText({ ...NOTHING_KNOWN, origin: value });
  assert.equal(origin(null), "Bought or built: not known");
  assert.equal(origin("bought"), "Bought");
  assert.equal(origin("built"), "Built in-house");
});

test("an application says what it runs on by name, or that nobody said", () => {
  const platforms = [platform("plat-2", "AWS"), platform("plat-1", "z/OS")];
  const on = (...platformIds: string[]): string =>
    platformText({ ...app("app-1", "Ledger"), platformIds }, platforms);
  assert.equal(on(), "Platform not known");
  assert.equal(on("plat-1"), "Runs on: z/OS");
  // In the order of the list, whatever the order of the ids.
  assert.equal(on("plat-1", "plat-2"), "Runs on: AWS, z/OS");
});

test("today is the day where the person is", () => {
  assert.equal(localDay(new Date(2027, 0, 1, 0, 5)), "2027-01-01");
  assert.equal(localDay(new Date(2027, 10, 30, 23, 55)), "2027-11-30");
});

test("a step names an application, and never shows its id", () => {
  assert.equal(applicationName(list, "app-1"), "Policy Admin");
  assert.equal(applicationName(list, "salesforce"), "Salesforce");
  assert.equal(applicationName(list, "app-gone"), "Removed application");
  assert.equal(applicationName({ kind: "loading" }, "app-1"), "Loading…");
  assert.equal(applicationName({ kind: "error" }, "app-1"), "Name unavailable");
});

test("a proposal loses what was removed since, but only when that is known", () => {
  const ids = ["app-gone", "app-1", "salesforce"];
  assert.deepEqual(stillOffered(list, ids), ["app-1", "salesforce"]);
  assert.deepEqual(stillOffered({ kind: "error" }, ids), ids);
});

test("a question offers every application of the client before a suggestion", () => {
  const apps = (n: number): Application[] =>
    Array.from({ length: n }, (_, i) => app(`app-${i}`, `App ${i}`));
  const suggestions = Array.from({ length: 17 }, (_, i) => ({
    ...crm,
    id: `s-${i}`,
  }));
  const offered = (n: number): string[] =>
    askChoices({ applications: apps(n), platforms: [], suggestions }).map((item) => item.id);
  assert.equal(offered(0).length, 8);
  assert.deepEqual(offered(2).slice(0, 3), ["app-0", "app-1", "s-0"]);
  assert.equal(offered(2).length, 8);
  assert.equal(offered(12).length, 12);
  assert.ok(offered(12).every((id) => id.startsWith("app-")));
});

test("the workshop changes the main application and keeps the others", () => {
  assert.deepEqual(withPrimary(["a", "b", "c"], "d"), ["d", "b", "c"]);
  assert.deepEqual(withPrimary(["a", "b", "c"], "b"), ["b", "c"]);
  assert.deepEqual(withPrimary(["a", "b", "c"], null), ["b", "c"]);
  assert.deepEqual(withPrimary([], "a"), ["a"]);
  assert.deepEqual(withPrimary(["a"], null), []);
});

test("an edit sends what the person changed, and nothing else", () => {
  const opened: Application = { ...app("app-1", "Ledger"), origin: "built" };
  assert.deepEqual(changedFacts(opened, { ...opened }), {});
  assert.deepEqual(
    changedFacts(opened, { ...opened, origin: null, ownerContact: "Ops" }),
    { origin: null, ownerContact: "Ops" },
  );
  const placed = { ...opened, platformIds: ["plat-1", "plat-2"] };
  assert.deepEqual(
    changedFacts(placed, { ...placed, platformIds: ["plat-1", "plat-2"] }),
    {},
  );
  assert.deepEqual(changedFacts(placed, { ...placed, platformIds: ["plat-2"] }), {
    platformIds: ["plat-2"],
  });
  // A platform runs on nothing, so nothing is sent about that.
  const aws: PlatformFacts = platform("plat-1", "AWS");
  assert.deepEqual(changedFacts(aws, { ...NOTHING_KNOWN, name: "AWS" }), {});
});

test("a failed read is not an empty list, and does not hide one", () => {
  const down = new BackendApiError("x", 503);
  assert.deepEqual(afterFailedRead({ kind: "loading" }, down), { kind: "error" });
  assert.equal(afterFailedRead(list, down), list);
  // Refused is not a failure that passes: this person may not see the list now.
  assert.deepEqual(afterFailedRead(list, new BackendApiError("x", 404)), {
    kind: "error",
  });
  assert.deepEqual(afterFailedRead(list, new BackendApiError("x", 401)), {
    kind: "auth",
  });
});

test("a step that is gone is not called a person", () => {
  assert.equal(
    tagFailure(new BackendApiError("Engagement not found", 404)),
    "Not saved: this step, or your access to it, is gone.",
  );
  assert.equal(
    tagFailure(new BackendApiError("Choose another name.", 409)),
    "Not saved: Choose another name.",
  );
});

function picker(inventory: InventoryView): string {
  return renderToStaticMarkup(
    createElement(ApplicationPicker, {
      inventory,
      value: null,
      placeholder: "Add application…",
      exclude: [],
      disabled: false,
      onPick: () => undefined,
      onAdd: async () => true,
      onRetry: () => undefined,
    }),
  );
}

test("the picker says which of three things is the case", () => {
  assert.match(picker({ kind: "loading" }), /Loading applications…/);
  assert.match(picker({ kind: "error" }), /unavailable.*Try again/);
  const empty: InventoryView = {
    kind: "ok",
    applications: [],
    platforms: [],
    suggestions: [],
  };
  assert.match(picker(empty), /Add application…/);
  assert.doesNotMatch(picker(empty), /unavailable|Loading/);
});

test("only someone who may edit the step can change what it runs on", () => {
  const panel = (canEdit: boolean): string =>
    renderToStaticMarkup(
      createElement(ApplicationTagPanel, {
        inventory: list,
        applicationIds: ["app-1"],
        canEdit,
        onTag: async () => null,
        onRetry: () => undefined,
      }),
    );
  assert.match(panel(true), /Policy Admin.*Remove Policy Admin.*Add application/);
  assert.match(panel(false), /Policy Admin/);
  assert.doesNotMatch(panel(false), /Remove|Add application|app-1/);
});

test("the limits on the form are the API's", () => {
  const api = (file: string): string =>
    readFileSync(
      new URL(`../../../../services/api/${file}`, import.meta.url),
      "utf8",
    );
  const [, year, month, day] =
    /_EARLIEST = date\((\d+), (\d+), (\d+)\)/.exec(api("inventory_router.py")) ?? [];
  const two = (value: string): string => value.padStart(2, "0");
  assert.equal(`${year}-${two(month)}-${two(day)}`, EARLIEST_DATE);
  const store = api("inventory_store.py");
  assert.ok(store.includes(`NAME_LENGTH = ${NAME_LENGTH}\n`));
  assert.ok(store.includes(`REMOVED = "${applicationName(list, "gone")}"`));
});
