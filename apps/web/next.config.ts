import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Isolate :3101 distDir so dual Playwright servers do not share `.next`.
  distDir: process.env.OTS_NEXT_DIST_DIR ?? ".next",
};

export default nextConfig;
