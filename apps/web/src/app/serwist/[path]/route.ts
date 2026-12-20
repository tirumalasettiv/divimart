import { createSerwistRoute } from "@serwist/turbopack";
import { OFFLINE_URL, RIDER_SHELLS } from "@/sw/offline-url";

export const { dynamic, dynamicParams, revalidate, generateStaticParams, GET } = createSerwistRoute(
  {
    swSrc: "src/sw/index.ts",
    // Evaluated once per build, so every release refetches the offline pages.
    additionalPrecacheEntries: [OFFLINE_URL, RIDER_SHELLS.en, RIDER_SHELLS.te].map((url) => ({
      url,
      revision: crypto.randomUUID(),
    })),
    useNativeEsbuild: true,
  },
);
