import { NetworkOnly, type RuntimeCaching } from "serwist";

/**
 * Pages and API responses can hold addresses, orders and phone numbers, so nothing is stored at
 * runtime. Only build assets and the offline page are cached, through the precache list.
 */
export const runtimeCaching: RuntimeCaching[] = [
  {
    matcher: ({ request }) => request.mode === "navigate",
    handler: new NetworkOnly(),
  },
];
