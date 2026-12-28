/**
 * Endpoints come from `apps/web/config/endpoints.json`, never from a literal in
 * source (PB-118). The file sits inside the Next project root because Next
 * resolves no module outside it — the repo root was tried first and the edge
 * bundle could not load it (see the review record, Pass 4). Precedence, decided in the design record and not emergent: a
 * non-empty environment variable wins, then the file, then an error naming the
 * key. There is no third rung — an unset variable must not silently select one
 * developer's machine.
 */
import endpointsConfig from "../../config/endpoints.json";

export type EndpointKey =
  | "services.fuseki.url"
  | "services.fuseki.dataset"
  | "services.keycloak.issuer"
  | "services.postgres.database"
  | "profiles.dev.web"
  | "profiles.dev.api"
  | "profiles.e2e.web"
  | "profiles.e2e.api"
  | "profiles.e2e.dataset"
  | "profiles.e2e.database"
  | "profiles.e2eAuthRequired.web"
  | "profiles.e2eAuthRequired.api"
  | "profiles.e2eProduction.web"
  | "profiles.e2eProduction.api";

function lookup(key: EndpointKey): string {
  let node: unknown = endpointsConfig;
  for (const part of key.split(".")) {
    if (typeof node !== "object" || node === null || !(part in node)) {
      throw new Error(`apps/web/config/endpoints.json has no value for ${key}`);
    }
    node = (node as Record<string, unknown>)[part];
  }
  if (typeof node !== "string" || node.trim() === "") {
    throw new Error(`apps/web/config/endpoints.json has no value for ${key}`);
  }
  return node;
}

/** The configured value. Throws, naming the key, when the file does not carry it. */
export function endpoint(key: EndpointKey): string {
  return lookup(key);
}

/**
 * `fromEnv` when it is set and non-empty, else the configured value. Browser
 * code must call this one and pass `process.env.NEXT_PUBLIC_…` as a literal:
 * Next inlines only a literal member access, so a dynamic `process.env[name]`
 * reaches the bundle as `undefined` and the override would silently stop
 * working.
 */
export function endpointOr(fromEnv: string | undefined, key: EndpointKey): string {
  if (fromEnv !== undefined && fromEnv.trim() !== "") {
    return fromEnv;
  }
  return lookup(key);
}

/** `envName` when it is set and non-empty, else the configured value. Node only. */
export function endpointFromEnvOr(envName: string, key: EndpointKey): string {
  return endpointOr(process.env[envName], key);
}

/**
 * The port of a configured URL, validated here because it is interpolated into
 * a shell command string for uvicorn and for `next dev`
 * (`validate-on-the-receiving-side`).
 */
export function portOf(key: EndpointKey): number {
  return portFromUrl(lookup(key), key);
}

/**
 * Exported so the range check is reachable from a test: every URL in
 * `apps/web/config/endpoints.json` is currently valid, and a guard no input can fail is
 * decoration rather than a gate (`gate-integrity`).
 */
export function portFromUrl(value: string, label: string): number {
  let raw = "";
  try {
    raw = new URL(value).port;
  } catch {
    throw new Error(`${label} = ${value} is not a URL, so it carries no port`);
  }
  const port = Number(raw);
  if (raw === "" || !Number.isInteger(port) || port < 1 || port > 65535) {
    throw new Error(`${label} = ${value} carries no usable port (expected 1-65535)`);
  }
  return port;
}
