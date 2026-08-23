import { afterEach, describe, expect, it } from "vitest";
import { ApiError } from "../../../../shared/api/apiError";
import {
  cacheObservationPage,
  enqueueOutbox,
  isOfflineTransportError,
  listOutbox,
  listSyncConflicts,
  readCachedObservationPage,
  removeOutbox,
  replaceSyncConflicts,
} from "./offlineStore";

afterEach(() => {
  window.localStorage.clear();
});

describe("agriculture offline outbox", () => {
  it("queues review ops and keeps observation cache for reconnect", () => {
    enqueueOutbox({
      id: "op-1",
      kind: "observation_review",
      target_id: "obs-1",
      expected_review_state: "unreviewed",
      payload: { status: "confirmed" },
    });
    expect(listOutbox()).toHaveLength(1);
    cacheObservationPage("run-1", {
      schema_version: "agriculture.v1",
      items: [],
      next_cursor: null,
      total: 0,
    });
    expect(readCachedObservationPage("run-1")?.total).toBe(0);
    removeOutbox(["op-1"]);
    expect(listOutbox()).toHaveLength(0);
    replaceSyncConflicts([
      {
        op_id: "op-1",
        kind: "observation_review",
        target_id: "obs-1",
        reason: "review_state_conflict",
        server_state: { review_state: "confirmed" },
        client_expected: { review_state: "unreviewed" },
      },
    ]);
    expect(listSyncConflicts()[0]?.reason).toBe("review_state_conflict");
  });

  it("treats transport failures as offline and API errors as online", () => {
    expect(isOfflineTransportError(new TypeError("Failed to fetch"))).toBe(true);
    expect(isOfflineTransportError(new ApiError(409, "conflict"))).toBe(false);
  });
});
