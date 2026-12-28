import { execFileSync } from "node:child_process";
import { join } from "node:path";
import { endpoint } from "../../lib/config/endpoints";
import { API_WRITE } from "../../lib/testing/budgets";

/**
 * Delete the browser suite's own Fuseki dataset (PB-155) and Postgres database
 * (PB-163).
 *
 * A run that cannot do it still counts: the next run empties the database before
 * it starts, and the dataset's engagements have new ids every time. It says so.
 */
export default async function dropE2eData(): Promise<void> {
  dropDatabase();
  await dropDataset();
}

function dropDatabase(): void {
  const root = join(__dirname, "../../../..");
  const helper = ["services/api/tests/own_database.py", "drop"];
  const requirements = ["--with-requirements", "services/api/requirements.txt"];
  try {
    execFileSync("uv", ["run", ...requirements, "python", ...helper], {
      cwd: root,
      stdio: "pipe",
      timeout: API_WRITE,
    });
  } catch (error) {
    const said = (error as { stderr?: Buffer }).stderr?.toString().trim().split("\n").at(-1);
    console.warn(`the browser suite's database was not deleted: ${said || String(error)}`);
  }
}

async function dropDataset(): Promise<void> {
  const dataset = endpoint("profiles.e2e.dataset");
  const base = process.env.FUSEKI_URL || endpoint("services.fuseki.url");
  const { FUSEKI_USER, FUSEKI_PASSWORD } = process.env;
  const login = Buffer.from(`${FUSEKI_USER}:${FUSEKI_PASSWORD}`);
  try {
    const reply = await fetch(`${base}/$/datasets/${dataset}`, {
      method: "DELETE",
      headers: { Authorization: `Basic ${login.toString("base64")}` },
    });
    // 404: no test opened a data model, or the last run already cleaned up.
    if (reply.ok || reply.status === 404) return;
    console.warn(`${dataset} was not deleted: Fuseki answered ${reply.status}`);
  } catch (error) {
    console.warn(`${dataset} was not deleted: ${String(error)}`);
  }
}
