import assert from "node:assert/strict";
import { test } from "node:test";
import { apiFetch, BackendApiError } from "@/lib/api/backend";
import {
  changedConceptFields,
  describeConceptFailure,
  describeRemovalFailure,
  fieldsFromConcept,
} from "./concept-form";
import type { OwlClass } from "@/lib/types";

const CONCEPT: OwlClass = {
  uri: "http://ots.local/ontology/Claim",
  label: "Claim",
  functionUnit: "sales",
  linkedBpmnElements: [],
  mappedConcepts: [],
  supportsGoals: [],
  equivalentSeeds: [],
  promotedConcepts: [],
  promotableConcepts: [],
};

test("only what was changed is sent", () => {
  const opened = fieldsFromConcept(CONCEPT);
  assert.equal(changedConceptFields(CONCEPT, opened), null);
  assert.deepEqual(
    changedConceptFields(CONCEPT, { ...opened, label: "Claims" }),
    { label: "Claims" },
  );
  assert.deepEqual(
    changedConceptFields(CONCEPT, { ...opened, functionUnit: "finance" }),
    { functionUnit: "finance" },
  );
});

test("taking the owner off is a change, and is sent as empty", () => {
  assert.deepEqual(
    changedConceptFields(CONCEPT, { label: "Claim", functionUnit: "" }),
    { functionUnit: "" },
  );
  const unowned = { ...CONCEPT, functionUnit: undefined };
  assert.deepEqual(fieldsFromConcept(unowned), {
    label: "Claim",
    functionUnit: "",
  });
  assert.equal(
    changedConceptFields(unowned, fieldsFromConcept(unowned)),
    null,
  );
});

test("refused by the rules, refused for its name and unavailable differ", () => {
  const violations = [
    { focus: "f", path: "p", message: "Needs a name.", severity: "Violation" },
  ];
  const rejected = describeConceptFailure(
    "“Claim” was not added",
    new BackendApiError("SHACL validation failed", 422, violations),
  );
  assert.equal(rejected.variant, "warning");
  assert.deepEqual(rejected.violations, violations);
  assert.match(rejected.message, /^“Claim” was not added.*data model rules/);

  const taken = describeConceptFailure(
    "“Claim” was not added",
    new BackendApiError("“Claim” already exists in Order to Cash.", 409),
  );
  assert.equal(taken.variant, "warning");
  assert.deepEqual(taken.violations, []);
  assert.equal(
    taken.message,
    "“Claim” was not added. “Claim” already exists in Order to Cash.",
  );

  for (const error of [
    new BackendApiError("The data service did not answer.", 503),
    new BackendApiError("Internal Server Error", 500),
    new BackendApiError("Failed to fetch", 0),
    new Error("anything else"),
  ]) {
    const down = describeConceptFailure("“Claim” was not added", error);
    assert.equal(down.variant, "error");
    assert.match(down.title, /unavailable/i);
    // The write may have landed before the answer was lost.
    assert.doesNotMatch(down.message, /was not added/);
    assert.match(down.message, /may not have been stored/);
  }
});

test("a removal that was refused and one without an answer differ", () => {
  const inUse = describeRemovalFailure(
    "Claim",
    new BackendApiError("“Claim” is in use. Goals: “Pay” (unlink).", 409),
  );
  assert.equal(inUse.variant, "warning");
  assert.equal(inUse.title, "Nothing was removed");
  assert.equal(inUse.message, "“Claim” is in use. Goals: “Pay” (unlink).");

  for (const error of [
    new BackendApiError("The data service did not answer.", 503),
    new BackendApiError("Failed to fetch", 0),
    new Error("anything else"),
  ]) {
    const down = describeRemovalFailure("Claim", error);
    assert.equal(down.variant, "error");
    assert.equal(down.title, "Data service unavailable");
    // It may have been removed before the answer was lost.
    assert.match(down.message, /“Claim” may or may not have been removed/);
  }
});

test("a change that is saved but not in the audit trail is not called lost", async (t) => {
  const message = "The change was saved, but it could not be written.";
  const answer = { detail: { message, saved: true } };
  // Signed out in a browser.
  Object.defineProperty(globalThis, "window", {
    configurable: true,
    value: { sessionStorage: { getItem: () => null } },
  });
  t.after(() => Reflect.deleteProperty(globalThis, "window"));
  t.mock.method(globalThis, "fetch", async () =>
    Response.json(answer, { status: 500 }),
  );
  const error: unknown = await apiFetch("/x").catch((reason: unknown) => reason);
  const said = {
    variant: "error",
    title: "Saved, but not recorded",
    message,
    violations: [],
  };
  assert.deepEqual(describeConceptFailure("Nothing was changed", error), said);
  assert.deepEqual(describeRemovalFailure("Claim", error), said);
});
