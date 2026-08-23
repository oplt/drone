import type { AgricultureMissionProfile } from "../../types";

export type AgriculturePlannerTemplate = {
  label: string;
  patch: Partial<AgricultureMissionProfile> & { altitude: number; rowSpacing: number };
};

export const AGRICULTURE_PLANNER_TEMPLATES: AgriculturePlannerTemplate[] = [
  {
    label: "Capture quality",
    patch: {
      preset: "repeat_monitoring",
      requested_analyses: ["quality", "coverage"],
      target_gsd_cm: 3,
      front_overlap_pct: 75,
      side_overlap_pct: 65,
      altitude: 40,
      rowSpacing: 8,
    },
  },
  {
    label: "Stand count",
    patch: {
      preset: "early_stand_count",
      requested_analyses: ["quality", "stand_count"],
      target_gsd_cm: 1.2,
      front_overlap_pct: 80,
      side_overlap_pct: 75,
      altitude: 22,
      rowSpacing: 5,
    },
  },
  {
    label: "Canopy / health",
    patch: {
      preset: "repeat_monitoring",
      requested_analyses: ["quality", "canopy_cover", "crop_health"],
      target_gsd_cm: 2,
      front_overlap_pct: 78,
      side_overlap_pct: 70,
      altitude: 30,
      rowSpacing: 6,
    },
  },
  {
    label: "Scouting",
    patch: {
      preset: "rgb_weed_water",
      requested_analyses: ["quality", "weed_detection", "standing_water"],
      target_gsd_cm: 1.5,
      front_overlap_pct: 80,
      side_overlap_pct: 75,
      altitude: 25,
      rowSpacing: 5,
    },
  },
];
