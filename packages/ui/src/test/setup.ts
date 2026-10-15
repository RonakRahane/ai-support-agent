import { afterEach } from "vitest";
import { cleanup } from "@testing-library/react";
import "@testing-library/jest-dom/vitest";

// Registered by hand: without vitest globals, Testing Library cannot clean up on its own.
afterEach(() => {
  cleanup();
});
