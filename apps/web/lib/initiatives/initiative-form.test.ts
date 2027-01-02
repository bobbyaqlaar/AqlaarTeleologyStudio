import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { InitiativeCard } from "@/components/initiatives/initiative-card";
import { InitiativeForm } from "@/components/initiatives/initiative-form";
import { InitiativeLinkage } from "@/components/initiatives/initiative-linkage";
import {
  blankFields,
  changedFields,
  fieldsFromInitiative,
  fieldsToSave,
  missingFrom,
  NOTE_LENGTH,
  type InitiativeFields,
} from "@/lib/initiatives/initiative-form";
import type { Initiative, OrgTheme } from "@/lib/types";

// PB-110: what the initiative form sends, and when it counts as unsaved.

const stored: Initiative = {
  id: "init-1",
  engagementId: "eng-1",
  name: "Shared record",
  narrative: "Two teams, one record.",
  streams: ["p2p", "o2c"],
  functionUnits: ["sales"],
  streamLinks: [],
  consolidates: ["Two intakes"],
  // Not in the themes' own order: the same content must not read as a change.
  orgImpact: { cx: "Faster", revenue: "", cost: "Less rework" },
  applications: [
    { applicationId: "b", name: "Ledger", effect: "replaces", note: "" },
    { applicationId: "a", name: "Billing", effect: "changes", note: "Dunning" },
  ],
  horizon: "now",
  status: "draft",
  source: "heuristic",
  editedByPerson: false,
  createdAt: "1",
  updatedAt: "2",
};
const opened = fieldsFromInitiative(stored);
const edit = (patch: Partial<InitiativeFields>) =>
  changedFields(opened, { ...opened, ...patch });

test("an opened initiative that nobody typed in is not unsaved", () => {
  assert.equal(edit({}), null);
  assert.equal(edit({ name: " Shared record " }), null);
  assert.equal(edit({ consolidates: ["Two intakes", "", "  "] }), null);
  assert.equal(edit({ orgImpact: { ...opened.orgImpact, ttm: " " } }), null);
  // Ticking a process off and on again puts it last.
  assert.equal(edit({ streams: ["o2c", "p2p"] }), null);
});

test("an edit sends only the fields that changed, cleaned", () => {
  assert.deepEqual(edit({ narrative: " Corrected. " }), {
    narrative: "Corrected.",
  });
  assert.deepEqual(edit({ streams: ["p2p"], horizon: "later" }), {
    streams: ["p2p"],
    horizon: "later",
  });
  assert.deepEqual(edit({ consolidates: ["Two intakes", " Late invoices "] }), {
    consolidates: ["Two intakes", "Late invoices"],
  });
  assert.deepEqual(edit({ orgImpact: { cost: "Less rework" } }), {
    orgImpact: { cost: "Less rework" },
  });
});

test("what it does to an application is a change, the order and the name are not", () => {
  const [ledger, billing] = opened.applications;
  assert.equal(edit({ applications: [billing, ledger] }), null);
  assert.equal(
    edit({ applications: [ledger, { ...billing, note: " Dunning " }] }),
    null,
  );
  assert.deepEqual(
    edit({ applications: [{ ...ledger, effect: "changes", note: " Reports " }] }),
    {
      applications: [{ applicationId: "b", effect: "changes", note: "Reports" }],
    },
  );
  assert.deepEqual(edit({ applications: [] }), { applications: [] });
});

test("replaces or changes is asked, not assumed", () => {
  const undecided = { applicationId: "c", effect: null, note: "" };
  assert.match(
    missingFrom({
      ...opened,
      applications: [...opened.applications, undecided],
    }) ?? "",
    /replaces or changes/,
  );
  assert.deepEqual(blankFields("o2c").applications, []);
});

test("the limit on a note is the API's", () => {
  const store = readFileSync(
    new URL("../../../../services/api/inventory_store.py", import.meta.url),
    "utf8",
  );
  assert.ok(store.includes(`NOTE_LENGTH = ${NOTE_LENGTH}\n`));
});

const none = (): void => undefined;
const card = (initiative: Initiative): string =>
  renderToStaticMarkup(
    createElement(InitiativeCard, {
      initiative,
      selected: false,
      canEdit: false,
      busy: false,
      message: null,
      onSelect: none,
      onEdit: none,
      onAccept: none,
      onDismiss: none,
      onRestore: none,
    }),
  ).replace(/<[^>]+>/g, "|");
const detail = (initiative: Initiative): string =>
  renderToStaticMarkup(createElement(InitiativeLinkage, { initiative })).replace(
    /(<[^>]+>)+/g,
    "|",
  );

test("the card says what it replaces and changes, the detail says which part", () => {
  const more = {
    ...stored,
    applications: [
      ...stored.applications,
      { applicationId: "c", name: "CRM", effect: "replaces" as const, note: "" },
    ],
  };
  assert.match(card(more), /Replaces:\|+ Ledger, CRM\|/);
  assert.match(card(more), /Changes:\|+ Billing\|/);
  assert.doesNotMatch(card(more), /Dunning/);
  assert.match(
    detail(more),
    /\|Replaces\|Ledger\|CRM\|Changes\|Billing: Dunning\|Consolidates\|/,
  );
  // Nothing is said where nothing was recorded.
  for (const shown of [card, detail]) {
    assert.doesNotMatch(shown({ ...stored, applications: [] }), /Replaces|Changes/);
  }
});

// PB-109, typed by hand: what the card calls each value, in the list's order.
const ON_THE_CARD: Record<OrgTheme, string> = {
  revenue: "Rev",
  cost: "Cost",
  cx: "CX",
  ttm: "TTM",
  ix: "Internal - Experience",
  risk: "Risk",
  brand: "Brand",
};
const REMINDER = "No business value named";
const form = (fields: InitiativeFields): string =>
  renderToStaticMarkup(
    createElement(InitiativeForm, {
      title: "Edit initiative",
      fields,
      processes: [],
      functions: [],
      applications: null,
      unsaved: false,
      locked: false,
      message: null,
      onChange: none,
      onSave: none,
      onDiscard: none,
    }),
  );

test("the card and the form say each of the seven values", () => {
  const ids = Object.keys(ON_THE_CARD) as OrgTheme[];
  for (const id of ids) {
    const orgImpact = { [id]: "Calmer work" };
    const shown = card({ ...stored, orgImpact });
    assert.match(shown, new RegExp(`\\|${ON_THE_CARD[id]}:\\|+ Calmer work\\|`));
    assert.ok(!shown.includes(REMINDER), id);
    const typed = form({ ...opened, orgImpact });
    assert.match(typed, new RegExp(`id="initiative-${id}"[^>]*value="Calmer work"`));
    assert.ok(!typed.includes(REMINDER), id);
    assert.deepEqual(edit({ orgImpact }), { orgImpact });
  }
  // Postgres gives the keys back in an order of its own.
  const all = Object.fromEntries([...ids].reverse().map((id) => [id, `+${id}`]));
  const order = [...card({ ...stored, orgImpact: all }).matchAll(/\+(\w+)/g)];
  assert.deepEqual(order.map(([, id]) => id), ids);
});

test("an initiative that names no value says so, and can still be saved", () => {
  for (const orgImpact of [{}, { cost: "" }, { ix: "  ", risk: "" }]) {
    const fields = { ...opened, orgImpact };
    assert.ok(card({ ...stored, orgImpact }).includes(`|${REMINDER}|`));
    assert.ok(form(fields).includes(REMINDER));
    assert.equal(missingFrom(fields), null);
  }
});

test("a new form starts on the process the page shows, with nothing unsaved", () => {
  const blank = blankFields("o2c");
  assert.deepEqual(blank.streams, ["o2c"]);
  assert.deepEqual(blankFields("").streams, []);
  assert.equal(changedFields(blank, blank), null);
  assert.deepEqual(changedFields(blank, { ...blank, name: "Idea" }), {
    name: "Idea",
  });
  assert.equal(fieldsToSave({ ...blank, name: " Idea " }).name, "Idea");
});

test("a form says what is missing before anything is sent", () => {
  assert.equal(missingFrom(opened), null);
  assert.match(missingFrom({ ...opened, name: "  " }) ?? "", /needs a name/);
  assert.match(
    missingFrom({ ...opened, streams: [] }) ?? "",
    /at least one process/,
  );
});
