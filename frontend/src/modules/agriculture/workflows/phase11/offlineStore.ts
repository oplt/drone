import { ApiError } from "../../../../shared/api/apiError";
import type { AgricultureObservationPage } from "../review/types";
import type { AgricultureSyncConflict, AgricultureSyncOp } from "./types";

const OUTBOX_KEY = "agriculture-outbox:v1";
const CACHE_KEY = "agriculture-observation-cache:v1";
const CONFLICT_KEY = "agriculture-sync-conflicts:v1";

type Listener = () => void;
const listeners = new Set<Listener>();

function notify(): void {
  listeners.forEach((listener) => listener());
}

export function subscribeAgricultureOutbox(listener: Listener): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

function readJson<T>(key: string, fallback: T): T {
  if (typeof window === "undefined") return fallback;
  try {
    const raw = window.localStorage.getItem(key);
    return raw ? (JSON.parse(raw) as T) : fallback;
  } catch {
    return fallback;
  }
}

function writeJson(key: string, value: unknown): void {
  if (typeof window === "undefined") return;
  window.localStorage.setItem(key, JSON.stringify(value));
  notify();
}

export function isOfflineTransportError(error: unknown): boolean {
  if (error instanceof ApiError) return false;
  if (error instanceof DOMException && error.name === "AbortError") return false;
  if (error instanceof TypeError) return true;
  return (
    error instanceof Error &&
    /failed to fetch|networkerror|load failed/i.test(error.message)
  );
}

export function listOutbox(): AgricultureSyncOp[] {
  return readJson<AgricultureSyncOp[]>(OUTBOX_KEY, []);
}

export function enqueueOutbox(op: AgricultureSyncOp): void {
  const next = listOutbox().filter((item) => item.id !== op.id);
  next.push(op);
  writeJson(OUTBOX_KEY, next);
}

export function removeOutbox(ids: string[]): void {
  const skip = new Set(ids);
  writeJson(
    OUTBOX_KEY,
    listOutbox().filter((item) => !skip.has(item.id)),
  );
}

export function listSyncConflicts(): AgricultureSyncConflict[] {
  return readJson<AgricultureSyncConflict[]>(CONFLICT_KEY, []);
}

export function replaceSyncConflicts(rows: AgricultureSyncConflict[]): void {
  writeJson(CONFLICT_KEY, rows);
}

export function cacheObservationPage(
  runId: string,
  page: AgricultureObservationPage,
): void {
  const current = readJson<Record<string, AgricultureObservationPage>>(CACHE_KEY, {});
  current[runId] = page;
  writeJson(CACHE_KEY, current);
}

export function readCachedObservationPage(
  runId: string,
): AgricultureObservationPage | null {
  return readJson<Record<string, AgricultureObservationPage>>(CACHE_KEY, {})[runId] ?? null;
}

export function newOutboxId(): string {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) {
    return crypto.randomUUID();
  }
  return `op-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
}
