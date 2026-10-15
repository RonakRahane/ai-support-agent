import { defineConfig } from "vitest/config";

export default defineConfig({
  test: {
    // jsdom rather than happy-dom: it is closer to a browser on disabled-button clicks, accessible names
    // and aria reflection, which these tests turn on; a pass on an approximate DOM proves little.
    environment: "jsdom",
    setupFiles: ["./src/test/setup.ts"],
    include: ["src/**/*.test.{ts,tsx}"],
    passWithNoTests: true,
    globals: false,
    clearMocks: true,
  },
});
