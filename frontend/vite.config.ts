import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// dev.sh sets this when the service is not on its usual port.
const apiPort = process.env.PETRI_API_PORT ?? "8000";

export default defineConfig({
  plugins: [react()],
  server: {
    // The browser sees one origin in development, as in production.
    // changeOrigin stays off so the service can compare Origin with Host.
    proxy: { "/api": { target: `http://127.0.0.1:${apiPort}`, changeOrigin: false } },
    // Shared fixtures live outside the frontend folder.
    fs: { allow: [".."] },
  },
  build: { chunkSizeWarningLimit: 1200 },
  test: { include: ["src/**/*.test.ts"], environment: "node" },
});
