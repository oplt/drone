import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { ThemeProvider, createTheme } from "@mui/material/styles";
import { describe, expect, it, vi } from "vitest";
import type { AgricultureMissionProfile } from "../types";
import {
  AgriculturePlannerForm,
  type AgriculturePlannerValues,
} from "./AgriculturePlannerForm";

vi.mock("./AgricultureGeometryMapEditor", () => ({
  AgricultureGeometryMapEditor: () => null,
}));

const profile: AgricultureMissionProfile = {
  flight_kind: "agriculture_survey",
  preset: "rgb_weed_water",
  crop_type: "",
  variety: "",
  season: "",
  growth_stage: "",
  row_direction_deg: null,
  expected_row_spacing_m: null,
  expected_plant_spacing_m: null,
  stand_gap_multiplier: 1.75,
  weed_density_cell_m: 10,
  weed_hotspot_percentile: 0.8,
  target_gsd_cm: 2,
  speed_mps: 5,
  front_overlap_pct: 70,
  side_overlap_pct: 60,
  camera_orientation: "nadir",
  fov_h_deg: 78,
  fov_v_deg: 62,
  camera_resolution_width_px: 4000,
  camera_resolution_height_px: 3000,
  focal_length_mm: null,
  grid_angle_deg: 0,
  sensor_inventory: ["rgb"],
  calibration_ids: [],
  requested_analyses: ["quality", "coverage"],
  repeat_interval_days: null,
};

const values: AgriculturePlannerValues = {
  altitude: 30,
  rowSpacing: 7.5,
  gridAngle: 0,
  safetyInset: 1.5,
  pattern: "boustrophedon",
  exclusionZones: [],
  checks: {},
  takeoff: "",
  landing: "",
  maxWaypointsPerSegment: 500,
};

function renderForm(overrides: Partial<Parameters<typeof AgriculturePlannerForm>[0]> = {}) {
  const onProfileChange = vi.fn();
  const onChange = vi.fn();
  render(
    <ThemeProvider theme={createTheme()}>
      <AgriculturePlannerForm
        profile={profile}
        values={values}
        onProfileChange={onProfileChange}
        onChange={onChange}
        disabled={false}
        onBuildPlan={vi.fn()}
        onEvaluate={vi.fn()}
        onAcknowledge={vi.fn()}
        onStart={vi.fn()}
        planStatus={null}
        preflightStatus={null}
        acknowledged={false}
        preflight={null}
        {...overrides}
      />
    </ThemeProvider>,
  );
  return { onProfileChange, onChange };
}

describe("AgriculturePlannerForm", () => {
  it("renders survey parameters and template chips", () => {
    renderForm();
    expect(screen.getByText("Survey parameters")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Capture quality" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Stand count" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Canopy / health" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Scouting" })).toBeInTheDocument();
  });

  it("applies a template patch to profile and planner values", async () => {
    const user = userEvent.setup();
    const { onProfileChange, onChange } = renderForm();
    await user.click(screen.getByRole("button", { name: "Capture quality" }));
    expect(onProfileChange).toHaveBeenCalledWith(
      expect.objectContaining({
        preset: "repeat_monitoring",
        requested_analyses: ["quality", "coverage"],
        target_gsd_cm: 3,
        front_overlap_pct: 75,
        side_overlap_pct: 65,
      }),
    );
    expect(onChange).toHaveBeenCalledWith({ altitude: 40, rowSpacing: 8 });
  });
});
