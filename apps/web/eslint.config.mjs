import { defineConfig, globalIgnores } from "eslint/config";
import nextVitals from "eslint-config-next/core-web-vitals";
import nextTs from "eslint-config-next/typescript";

const eslintConfig = defineConfig([
  ...nextVitals,
  ...nextTs,
  // Override default ignores of eslint-config-next.
  globalIgnores([
    // Default ignores of eslint-config-next:
    ".next/**",
    "out/**",
    "build/**",
    "next-env.d.ts",
    // The dist dir Playwright's sso-required webServer builds into
    // (OTS_NEXT_DIST_DIR in playwright.config.ts). PB-120.
    ".next-sso-required/**",
    // The production build playwright.production.config.ts makes. PB-152.
    ".next-production/**",
  ]),
]);

export default eslintConfig;
