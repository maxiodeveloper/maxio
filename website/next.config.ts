import path from "node:path";
import type { NextConfig } from "next";

// The shared brand kit lives one level up in ../brand, so the repo root is the
// build root. This lets the site import ../brand/tokens.css and tokens.ts.
const repoRoot = path.join(__dirname, "..");

const nextConfig: NextConfig = {
  // Static export: the VPS serves out/ as plain files from nginx
  // (/var/www/maxio/releases/<name>, symlinked as current).
  output: "export",
  // /download is exported as download/index.html, which is what nginx's "try_files $uri $uri/" finds.
  trailingSlash: true,
  turbopack: { root: repoRoot },
  outputFileTracingRoot: repoRoot,
};

export default nextConfig;
