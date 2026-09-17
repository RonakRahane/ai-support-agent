import path from "node:path";
import type { NextConfig } from "next";

// pnpm links dependencies from the monorepo root, so Turbopack and file tracing must start there.
const MONOREPO_ROOT = path.join(__dirname, "../..");

const nextConfig: NextConfig = {
  outputFileTracingRoot: MONOREPO_ROOT,
  turbopack: { root: MONOREPO_ROOT },
  images: {
    unoptimized: true,
  },
};

export default nextConfig;
