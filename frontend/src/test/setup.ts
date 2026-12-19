import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { toHaveNoViolations } from "jest-axe";
import { afterAll, afterEach, beforeAll, expect } from "vitest";
import { transferableAbortController } from "node:util";
import { server } from "./msw/server";

(globalThis as typeof globalThis & { IS_REACT_ACT_ENVIRONMENT: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
// Node fetch/MSW requires a Node AbortSignal; jsdom installs its own realm's constructor.
globalThis.AbortController = transferableAbortController().constructor as typeof AbortController;

expect.extend(toHaveNoViolations);
if (!window.URL.createObjectURL) {
  window.URL.createObjectURL = () => "blob:test-worker";
}
if (!window.URL.revokeObjectURL) {
  window.URL.revokeObjectURL = () => undefined;
}
beforeAll(() => server.listen({ onUnhandledRequest: "error" }));
afterEach(() => {
  server.resetHandlers();
  cleanup();
  window.localStorage.removeItem("agriculture-outbox:v1");
  window.localStorage.removeItem("agriculture-observation-cache:v1");
  window.localStorage.removeItem("agriculture-sync-conflicts:v1");
});
afterAll(() => server.close());
