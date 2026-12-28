import assert from "node:assert/strict";
import { test } from "node:test";
import { engagementRole, ownRecord } from "./engagement-role";

test("the lower of the sign-in role and the recorded role applies", () => {
  const cases = (["consultant", "stakeholder", "administrator"] as const).map(
    (signedIn) => [
      signedIn,
      ...([undefined, "consultant", "stakeholder"] as const).map((recorded) =>
        engagementRole(signedIn, recorded),
      ),
    ],
  );
  // The same table as test_the_lower_of_the_two_roles_applies in the API.
  assert.deepEqual(cases, [
    ["consultant", "consultant", "consultant", "stakeholder"],
    ["stakeholder", "stakeholder", "stakeholder", "stakeholder"],
    ["administrator", "administrator", "administrator", "administrator"],
  ]);
});

test("a person's record is found by id, never by name", () => {
  const sam = { userId: "u1", displayName: "Sam", role: "stakeholder" } as const;
  const other = { ...sam, userId: "u2" };
  assert.equal(ownRecord([other, sam], "u1"), sam);
  assert.equal(ownRecord([other], "Sam"), null);
  assert.equal(ownRecord(undefined, "u1"), null);
});
