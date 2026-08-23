import type { AgricultureMapGeoJson } from "../../components/agriculture-analysis-map/types";
import type { AgricultureObservation } from "./types";

export const OBSERVATION_LAYERS = new Set([
  "all",
  "weed",
  "standing_water",
  "stand_count",
  "emergence_issue",
  "abnormal_crop_health_signature",
  "agriculture_anomaly",
]);

export function buildReviewMapGeojson(
  layer: string,
  spatialGeojson: AgricultureMapGeoJson | undefined,
  layerGeojson: AgricultureMapGeoJson | undefined,
  rows: AgricultureObservation[],
  prioritizedHotspots?: AgricultureMapGeoJson | null,
): AgricultureMapGeoJson {
  if (OBSERVATION_LAYERS.has(layer)) {
    if (
      layer === "all" &&
      prioritizedHotspots?.features?.length
    ) {
      return prioritizedHotspots;
    }
    return (
      spatialGeojson ?? {
        type: "FeatureCollection",
        features: rows.map((row) => ({
          type: "Feature",
          geometry: row.geometry_geojson,
          properties: {
            observation_id: row.id,
            observation_type: row.observation_type,
            severity: row.severity,
            confidence: row.confidence,
          },
        })),
      }
    );
  }
  return layerGeojson ?? { type: "FeatureCollection", features: [] };
}
