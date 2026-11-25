import assert from "node:assert/strict";
import { test } from "node:test";

import { connectorInstanceUrl } from "./instance-url";

test("a missing connector URL is empty", () => {
  assert.equal(connectorInstanceUrl(undefined), "");
  assert.equal(connectorInstanceUrl(null), "");
  assert.equal(connectorInstanceUrl("  "), "");
});

test("a stored connector URL is kept", () => {
  assert.equal(
    connectorInstanceUrl("https://customer.example/crm"),
    "https://customer.example/crm",
  );
});
