import type { NextConfig } from "next";
import path from "path";

const nextConfig: NextConfig = {
  turbopack: {
    // CRITICAL: Must be absolute path to prevent Next.js from scanning your
    // entire home directory (/Users/rakeshjiyani/) instead of just the project.
    // This was the root cause of the 50GB+ memory consumption / Malloc crashes.
    root: path.resolve(__dirname),
  },
  typescript: {
    ignoreBuildErrors: true,
  },
  reactStrictMode: false,
};

export default nextConfig;
