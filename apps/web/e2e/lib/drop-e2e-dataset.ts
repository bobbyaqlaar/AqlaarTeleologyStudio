import { endpoint } from "../../lib/config/endpoints";

/**
 * Delete the browser suite's own Fuseki dataset (PB-155).
 *
 * A run that cannot do it still counts: the suite's engagements have new ids
 * every time, so leftovers cost disk space and nothing else. It says so.
 */
export default async function dropE2eDataset(): Promise<void> {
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
