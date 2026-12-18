import type { NextConfig } from "next";
import { PHASE_DEVELOPMENT_SERVER } from "next/constants";

export default function createNextConfig(phase: string): NextConfig {
  const isDev = phase === PHASE_DEVELOPMENT_SERVER;
  return {
    distDir: isDev ? ".next-dev" : ".next",
    // Keep static export for production builds while allowing clean 404 fallback on unknown URLs in `next dev`.
    output: isDev ? undefined : "export",
    trailingSlash: true,
    images: {
      unoptimized: true,
    },
  };
}
