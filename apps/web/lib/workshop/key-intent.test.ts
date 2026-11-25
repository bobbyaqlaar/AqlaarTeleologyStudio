import assert from "node:assert/strict";
import { test } from "node:test";

import { workshopKeyIntent, type KeyTargetNode } from "./key-intent";

interface FakeNodeOptions {
  readonly tagName?: string;
  readonly role?: string;
  readonly contentEditable?: boolean;
}

/** Builds a node whose first entry is the event target and the rest its ancestors. */
function chain(...nodes: readonly FakeNodeOptions[]): KeyTargetNode {
  let parent: KeyTargetNode | null = null;
  for (const options of [...nodes].reverse()) {
    const role = options.role ?? null;
    const current: KeyTargetNode = {
      tagName: options.tagName ?? "DIV",
      isContentEditable: options.contentEditable ?? false,
      getAttribute: (name: string): string | null =>
        name === "role" ? role : null,
      parentElement: parent,
    };
    parent = current;
  }
  if (!parent) {
    throw new Error("chain needs at least one node");
  }
  return parent;
}

const body = chain({ tagName: "BODY" });

test("a slide key on no control moves the slide", () => {
  assert.equal(workshopKeyIntent(" ", body), "next");
  assert.equal(workshopKeyIntent("ArrowRight", body), "next");
  assert.equal(workshopKeyIntent("ArrowLeft", body), "previous");
});

test("a key the workshop does not use is left alone", () => {
  assert.equal(workshopKeyIntent("Enter", body), null);
  assert.equal(workshopKeyIntent("ArrowUp", body), null);
  assert.equal(workshopKeyIntent("ArrowDown", body), null);
  assert.equal(workshopKeyIntent("a", body), null);
  assert.equal(workshopKeyIntent("Escape", body), null);
});

test("a missing target still moves the slide", () => {
  assert.equal(workshopKeyIntent(" ", null), "next");
  assert.equal(workshopKeyIntent("ArrowLeft", null), "previous");
});

test("a focused button keeps Space", () => {
  const button = chain({ tagName: "BUTTON" }, { tagName: "DIV" });
  assert.equal(workshopKeyIntent(" ", button), null);
  assert.equal(workshopKeyIntent("ArrowRight", button), null);
  assert.equal(workshopKeyIntent("ArrowLeft", button), null);
});

test("a label nested in a button keeps Space", () => {
  const label = chain(
    { tagName: "SPAN" },
    { tagName: "BUTTON" },
    { tagName: "DIV" },
  );
  assert.equal(workshopKeyIntent(" ", label), null);
});

test("an icon nested in a button keeps Space", () => {
  const icon = chain({ tagName: "svg" }, { tagName: "BUTTON" });
  assert.equal(workshopKeyIntent(" ", icon), null);
});

test("an element with no isContentEditable is still read", () => {
  // An SVGElement has no isContentEditable. The component passes any Element,
  // so the walk must not stop at one.
  const svgInButton: KeyTargetNode = {
    tagName: "svg",
    getAttribute: () => null,
    parentElement: chain({ tagName: "BUTTON" }),
  };
  assert.equal(workshopKeyIntent(" ", svgInButton), null);
});

test("a select trigger keeps Space and the arrows", () => {
  const trigger = chain({ tagName: "BUTTON", role: "combobox" });
  assert.equal(workshopKeyIntent(" ", trigger), null);
  assert.equal(workshopKeyIntent("ArrowRight", trigger), null);
  assert.equal(workshopKeyIntent("ArrowLeft", trigger), null);
});

test("an option row in a portaled popup keeps the arrows", () => {
  const option = chain(
    { tagName: "DIV", role: "option" },
    { tagName: "DIV", role: "listbox" },
    { tagName: "BODY" },
  );
  assert.equal(workshopKeyIntent("ArrowLeft", option), null);
  assert.equal(workshopKeyIntent(" ", option), null);
});

test("the popup itself keeps the arrows", () => {
  const popup = chain({ tagName: "DIV", role: "listbox" }, { tagName: "BODY" });
  assert.equal(workshopKeyIntent("ArrowRight", popup), null);
});

test("native text controls keep Space", () => {
  assert.equal(workshopKeyIntent(" ", chain({ tagName: "TEXTAREA" })), null);
  assert.equal(workshopKeyIntent(" ", chain({ tagName: "INPUT" })), null);
  assert.equal(workshopKeyIntent("ArrowLeft", chain({ tagName: "INPUT" })), null);
});

test("a native select keeps the arrows", () => {
  assert.equal(workshopKeyIntent("ArrowRight", chain({ tagName: "SELECT" })), null);
});

test("a contenteditable region keeps Space", () => {
  const region = chain({ tagName: "DIV", contentEditable: true });
  assert.equal(workshopKeyIntent(" ", region), null);
});

test("a node inside a contenteditable region keeps Space", () => {
  const inner = chain(
    { tagName: "SPAN" },
    { tagName: "DIV", contentEditable: true },
  );
  assert.equal(workshopKeyIntent(" ", inner), null);
});

test("other widget roles keep their keys", () => {
  for (const role of [
    "checkbox",
    "menuitem",
    "radio",
    "slider",
    "spinbutton",
    "switch",
    "tab",
    "textbox",
    "treeitem",
  ]) {
    assert.equal(
      workshopKeyIntent(" ", chain({ tagName: "DIV", role })),
      null,
      `role ${role} should keep Space`,
    );
  }
});

test("a role token list is read token by token", () => {
  const option = chain({ tagName: "DIV", role: "presentation option" });
  assert.equal(workshopKeyIntent("ArrowLeft", option), null);
});

test("a link does not block the slide", () => {
  const link = chain({ tagName: "A" }, { tagName: "DIV" });
  assert.equal(workshopKeyIntent(" ", link), "next");
  assert.equal(workshopKeyIntent("ArrowLeft", link), "previous");
});

test("a non-widget role does not block the slide", () => {
  const heading = chain({ tagName: "DIV", role: "heading" }, { tagName: "DIV" });
  assert.equal(workshopKeyIntent(" ", heading), "next");
});
