export function missionStatusPollInterval(
  flightId: string | null | undefined,
  pollMs: number,
  hidden: boolean,
): number {
  const interval = flightId ? pollMs : 30_000;
  return hidden ? Math.max(60_000, interval * 4) : interval;
}
