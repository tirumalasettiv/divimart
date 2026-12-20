import { defineConfig, devices } from "@playwright/test";

/** Needs the stack running (`make dev`) on a database you do not mind adding test customers to. */
export default defineConfig({
  testDir: "./tests/e2e",
  testMatch: "**/*.test.ts",
  outputDir: "../../temp/playwright",
  fullyParallel: true,
  workers: 4,
  projects: [
    { name: "shop", testIgnore: "**/delivery-day.test.ts" },
    // Closes the week's orders, which would pull the rug from under the tests that are ordering.
    { name: "delivery-day", testMatch: "**/delivery-day.test.ts", dependencies: ["shop"] },
  ],
  timeout: 45_000,
  use: {
    baseURL: "http://localhost:3000",
    ...devices["Pixel 5"],
    viewport: { width: 390, height: 844 },
    screenshot: "only-on-failure",
    actionTimeout: 10_000,
  },
});
