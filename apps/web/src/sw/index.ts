/// <reference lib="esnext" />
/// <reference lib="webworker" />
import { type PrecacheEntry, Serwist, type SerwistGlobalConfig } from "serwist";
import { OFFLINE_URL, offlinePageFor, RIDER_SHELLS } from "./offline-url";
import { runtimeCaching } from "./runtime-caching";

declare global {
  interface WorkerGlobalScope extends SerwistGlobalConfig {
    __SW_MANIFEST: (PrecacheEntry | string)[] | undefined;
  }
}

declare const self: ServiceWorkerGlobalScope;

const serwist = new Serwist({
  precacheEntries: self.__SW_MANIFEST,
  skipWaiting: true,
  clientsClaim: true,
  runtimeCaching,
  fallbacks: {
    entries: [RIDER_SHELLS.en, RIDER_SHELLS.te, OFFLINE_URL].map((url) => ({
      url,
      matcher: ({ request }) =>
        request.destination === "document" && offlinePageFor(new URL(request.url).pathname) === url,
    })),
  },
});

serwist.addEventListeners();
