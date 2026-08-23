import type { AgricultureObservation, RankedFinding } from "../../types";

export const OUTCOME_OPTIONS = [
  "confirmed_present",
  "false_positive",
  "treated",
  "unresolved",
  "other",
] as const;

export function factorSummary(factors: Record<string, unknown>): string {
  const parts: string[] = [];
  for (const [key, value] of Object.entries(factors)) {
    if (!value || typeof value !== "object") continue;
    const factor = value as { factor?: number; contribution?: number };
    if (typeof factor.contribution === "number") {
      parts.push(`${key} ${factor.contribution.toFixed(2)}`);
    }
  }
  return parts.slice(0, 4).join(" · ") || "No factor breakdown";
}

export function observationFromFinding(
  runId: string,
  finding: RankedFinding,
): AgricultureObservation {
  return {
    id: finding.observation_id,
    run_id: runId,
    flight_id: "",
    field_id: 0,
    observation_type: finding.observation_type || "finding",
    zone_kind: "observation",
    geometry_geojson: finding.geometry_geojson,
    georef_status: finding.georef_status || "unresolved",
    area_m2: finding.area_m2,
    severity: finding.severity,
    confidence: finding.confidence,
    uncertainty: {},
    provenance: finding.provenance,
    first_detected: null,
    last_detected: null,
    trend: "unknown",
    evidence_ids: (finding.evidence_ids || []).map(String),
    sensor_values: {},
    model_version: finding.model_version,
    review_state: finding.review_state || "unreviewed",
    review_label: null,
    review_note: null,
    assigned_to_user_id: finding.assigned_to_user_id,
    reviewed_at: null,
    merged_into_id: finding.merged_into_id,
    member_observation_ids: finding.member_observation_ids,
  };
}
