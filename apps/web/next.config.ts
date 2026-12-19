import { withSerwist } from "@serwist/turbopack";
import type { NextConfig } from "next";
import createNextIntlPlugin from "next-intl/plugin";

const nextConfig: NextConfig = {
  output: "standalone",
  poweredByHeader: false,
  // Stops `next dev` writing its own AGENTS.md; this repo's rules live in its CLAUDE.md files.
  agentRules: false,
  experimental: { agentUpgrade: false },
};

export default createNextIntlPlugin("./src/i18n/request.ts")(withSerwist(nextConfig));
