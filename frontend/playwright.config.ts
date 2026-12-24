import { defineConfig } from "@playwright/test";

const url = "http://127.0.0.1:8123";

export default defineConfig({
  testDir: "e2e",
  // One service is shared; each test works in its own project.
  fullyParallel: true,
  workers: 4,
  reporter: "list",
  use: {
    baseURL: url,
    // The installed browser, so no separate download is needed.
    channel: process.env.PETRI_BROWSER_CHANNEL ?? "chrome",
    // The interface starts in the browser's language.
    locale: "en-US",
    viewport: { width: 1440, height: 900 },
    trace: "retain-on-failure",
  },
  projects: [
    { name: "review", testMatch: "review.spec.ts" },
    // Timings mean little while other tests compete for the processor.
    { name: "performance", testMatch: "performance.spec.ts", dependencies: ["review"], workers: 1 },
  ],
  webServer: {
    command: "node e2e/serve.mjs 8123",
    url: `${url}/api/health`,
    reuseExistingServer: false,
    gracefulShutdown: { signal: "SIGTERM", timeout: 5000 },
  },
});
