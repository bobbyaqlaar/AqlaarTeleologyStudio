import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  distDir: process.env.OTS_NEXT_DIST_DIR ?? ".next",
};

export default nextConfig;
