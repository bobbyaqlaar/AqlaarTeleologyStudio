/**
 * Credentials come from the environment, never from source (PB-119).
 *
 * Call this where the value is used, not at module level: a throw while
 * Playwright collects a spec takes down the whole project's run, and the specs
 * that need these values cannot pass without Keycloak anyway.
 */
const TEMPLATE = ".env.example";

export function requiredSecret(envName: string): string {
  const value = process.env[envName];
  if (value === undefined || value.trim() === "") {
    throw new Error(
      `${envName} is not set. Credentials come from the environment, not from source: ` +
        `add it to the gitignored .env, which ${TEMPLATE} documents.`,
    );
  }
  return value;
}
