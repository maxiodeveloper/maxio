import path from "node:path";
import type { NextConfig } from "next";

// The shared brand kit lives one level up in ../brand, so the repo root is the
// build root. This lets the site import ../brand/tokens.css and tokens.ts.
const repoRoot = path.join(__dirname, "..");

const nextConfig: NextConfig = {
  turbopack: { root: repoRoot },
  outputFileTracingRoot: repoRoot,
};

export default nextConfig;
