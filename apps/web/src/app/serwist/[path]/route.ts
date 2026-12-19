import { createSerwistRoute } from "@serwist/turbopack";
import { OFFLINE_URL } from "@/sw/offline-url";

export const { dynamic, dynamicParams, revalidate, generateStaticParams, GET } = createSerwistRoute(
  {
    swSrc: "src/sw/index.ts",
    // Evaluated once per build, so every release refetches the offline page.
    additionalPrecacheEntries: [{ url: OFFLINE_URL, revision: crypto.randomUUID() }],
    useNativeEsbuild: true,
  },
);
