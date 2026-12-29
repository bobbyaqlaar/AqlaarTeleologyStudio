import assert from "node:assert/strict";
import { afterEach, test } from "node:test";
import { ontologyService } from "./ontology-service";

const realFetch = globalThis.fetch;

afterEach(() => {
  globalThis.fetch = realFetch;
  Reflect.deleteProperty(globalThis, "window");
});

/** Plan S16: 15 methods and none created a class. A silent removal fails here. */
test("the service can create and remove a class", () => {
  assert.equal(typeof ontologyService.removeClass, "function");
  assert.equal(typeof ontologyService.createClass, "function");
  assert.equal(Object.keys(ontologyService).length, 17);
});

test("createClass posts no URI, and removeClass posts only the URI", async () => {
  // A browser that is not signed in, so no Next.js request is needed.
  Object.defineProperty(globalThis, "window", {
    configurable: true,
    value: { sessionStorage: { getItem: () => null } },
  });
  const sent: { url: string; init?: RequestInit }[] = [];
  globalThis.fetch = async (url, init) => {
    sent.push({ url: String(url), init });
    return Response.json({ uri: "http://ots.local/ontology/Concept_1" });
  };
  const created = await ontologyService.createClass("eng-1", "custom-claims", {
    label: "Endorsement",
    functionUnit: "",
  });
  assert.equal(created.uri, "http://ots.local/ontology/Concept_1");
  assert.equal(sent.length, 1);
  assert.match(sent[0].url, /\/api\/v1\/ontology\/eng-1\/custom-claims\/classes$/);
  assert.equal(sent[0].init?.method, "POST");
  assert.deepEqual(JSON.parse(String(sent[0].init?.body)), {
    label: "Endorsement",
    functionUnit: "",
  });

  globalThis.fetch = async (url, init) => {
    sent.push({ url: String(url), init });
    return new Response(null, { status: 204 });
  };
  await ontologyService.removeClass("eng-1", "custom-claims", created.uri);
  assert.match(
    sent[1].url,
    /\/api\/v1\/ontology\/eng-1\/custom-claims\/classes\/remove$/,
  );
  assert.equal(sent[1].init?.method, "POST");
  assert.deepEqual(JSON.parse(String(sent[1].init?.body)), {
    uri: created.uri,
  });
});
