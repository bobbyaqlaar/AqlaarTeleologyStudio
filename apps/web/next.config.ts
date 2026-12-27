import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Isolate :3101 distDir so dual Playwright servers do not share `.next`.
  distDir: process.env.OTS_NEXT_DIST_DIR ?? ".next",
  experimental: {
    // `unauthorized()` and `forbidden()` in lib/engagement/require-engagement.ts
    // (PB-152). Experimental in Next 16.2.9, turned on by the owner's decision
    // of 2026-12-27; e2e/production-errors.spec.ts fails if they stop working.
    authInterrupts: true,
  },
};

export default nextConfig;
