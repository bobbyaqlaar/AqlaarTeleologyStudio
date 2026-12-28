import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { test } from "node:test";

/** The API hides people, and the dialog says after how long: two copies (PB-160). */
test("the picker names the same period the API applies", () => {
  const router = readFileSync(
    join(process.cwd(), "../../services/api/engagements_router.py"),
    "utf8",
  );
  const dialog = readFileSync(
    join(process.cwd(), "components/people/person-dialog.tsx"),
    "utf8",
  );
  const days = /^PICKER_WINDOW = timedelta\(days=(\d+)\)/m.exec(router)?.[1];
  const months = /^const SIGNED_IN = "within the last (\d+) months";/m.exec(
    dialog,
  )?.[1];
  assert.ok(days, "PICKER_WINDOW was not found");
  assert.ok(months, "SIGNED_IN was not found");
  // Never early: 12 months across a leap day are 366 days.
  assert.equal(Number(days), Math.ceil((Number(months) / 12) * 366));
});
