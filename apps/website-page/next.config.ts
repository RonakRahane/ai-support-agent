import path from "node:path";
import type { NextConfig } from "next";

const MONOREPO_ROOT = path.join(__dirname, "../..");

const nextConfig: NextConfig = {
  outputFileTracingRoot: MONOREPO_ROOT,
  turbopack: { root: MONOREPO_ROOT },
  images: {
    unoptimized: true,
  },
};

export default nextConfig;
