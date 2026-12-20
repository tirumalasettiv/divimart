import { withSerwist } from "@serwist/turbopack";
import type { NextConfig } from "next";
import createNextIntlPlugin from "next-intl/plugin";

const nextConfig: NextConfig = {
  output: "standalone",
  poweredByHeader: false,
  // Stops `next dev` writing its own AGENTS.md; this repo's rules live in its CLAUDE.md files.
  agentRules: false,
  experimental: { agentUpgrade: false },
  // Its floating badge would cover the navigation bar.
  devIndicators: false,
  // On a laptop this puts the API and the product photos on the web app's origin, which CloudFront does once deployed.
  rewrites: async () =>
    process.env.NODE_ENV === "development"
      ? [
          {
            source: "/api/:path*",
            destination: `${process.env.API_INTERNAL_URL ?? "http://localhost:8000"}/api/:path*`,
          },
          {
            source: "/media/:path*",
            destination: `${process.env.MEDIA_ORIGIN_URL ?? "http://localhost:9000/divimart-dev-media-public"}/:path*`,
          },
        ]
      : [],
};

export default createNextIntlPlugin("./src/i18n/request.ts")(withSerwist(nextConfig));
