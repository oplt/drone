import type {
  MissionCommandAuditResponse,
  MissionLifecycleState,
  MissionStateTransitionResponse,
} from "../types";

type ChipColor =
  | "default"
  | "primary"
  | "secondary"
  | "error"
  | "info"
  | "success"
  | "warning";

export type TimelineEntry = {
  key: string;
  kind: "transition" | "command";
  label: string;
  state: string | null;
  detail: string;
  occurredAt: number;
};

export function formatTs(ts: number | null | undefined): string {
  if (!ts) return "—";
  const millis = ts > 1e12 ? ts : ts * 1000;
  return new Date(millis).toLocaleString();
}

export function stateChipColor(
  state: MissionLifecycleState | string | null | undefined,
): ChipColor {
  switch (state) {
    case "running":
    case "airborne":
    case "resumed":
      return "primary";
    case "paused":
    case "preflight":
    case "queued":
    case "planned":
      return "warning";
    case "completed":
      return "success";
    case "aborting":
    case "aborted":
    case "failed":
      return "error";
    default:
      return "default";
  }
}

export function opsChipColor(
  status: "healthy" | "degraded" | "offline" | string | null | undefined,
): ChipColor {
  switch (status) {
    case "healthy":
      return "success";
    case "degraded":
      return "warning";
    case "offline":
      return "error";
    default:
      return "default";
  }
}

export function buildMissionTimeline(
  audit: MissionCommandAuditResponse[],
  transitions: MissionStateTransitionResponse[],
): TimelineEntry[] {
  const entries: TimelineEntry[] = [];

  transitions.forEach((transition, index) => {
    const state = transition.state ?? null;
    const trigger = transition.trigger ? `via ${transition.trigger}` : "";
    const reason = transition.reason ? ` · ${transition.reason}` : "";
    entries.push({
      key: `transition-${transition.command_id ?? index}-${transition.entered_at ?? index}`,
      kind: "transition",
      label: state ?? "transition",
      state,
      detail: `${trigger}${reason}`.replace(/^ · /, "") || "State changed",
      occurredAt: Number(transition.entered_at ?? 0),
    });
  });

  audit.forEach((command) => {
    const status = command.accepted ? "accepted" : "rejected";
    const message = command.message ? ` · ${command.message}` : "";
    entries.push({
      key: `command-${command.command_id}`,
      kind: "command",
      label: command.command.toUpperCase(),
      state: command.state_after ?? null,
      detail: `${status} · ${command.state_before} → ${command.state_after}${message}`,
      occurredAt: Number(command.requested_at ?? 0),
    });
  });

  return entries.sort((a, b) => b.occurredAt - a.occurredAt);
}
