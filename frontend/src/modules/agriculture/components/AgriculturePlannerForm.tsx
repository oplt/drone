import { Chip, Stack, Typography } from "@mui/material";
import { Formik, Form } from "formik";
import type { AgricultureMissionProfile } from "../types";
import type { AgriculturePreflightSnapshot } from "../types";
import { AgricultureGeometryMapEditor } from "./AgricultureGeometryMapEditor";
import type { AgricultureLonLat } from "../geometry";
import {
  agriculturePlannerSchema,
  type AgriculturePlannerFormValues,
} from "../../../shared/forms/opsValidation";
import { AGRICULTURE_PLANNER_TEMPLATES } from "../workflows/planner/agriculturePlannerTemplates";
import { AgriculturePlannerParameterFields } from "./AgriculturePlannerParameterFields";
import { AgriculturePlannerAdvancedSection } from "./AgriculturePlannerAdvancedSection";
import { AgriculturePlannerLaunchActions } from "./AgriculturePlannerLaunchActions";

export type AgriculturePlannerValues = {
  altitude: number;
  rowSpacing: number;
  gridAngle: number;
  safetyInset: number;
  pattern: "boustrophedon" | "crosshatch";
  exclusionZones: Array<Record<string, unknown>>;
  checks: Record<string, boolean | null>;
  takeoff: string;
  landing: string;
  maxWaypointsPerSegment: number;
};

function toFormValues(
  values: AgriculturePlannerValues,
  profile: AgricultureMissionProfile,
): AgriculturePlannerFormValues {
  return {
    altitude: values.altitude,
    rowSpacing: values.rowSpacing,
    gridAngle: values.gridAngle,
    safetyInset: values.safetyInset,
    front_overlap_pct: profile.front_overlap_pct,
    side_overlap_pct: profile.side_overlap_pct,
  };
}

export function AgriculturePlannerForm({
  profile,
  values,
  onProfileChange,
  onChange,
  disabled,
  onBuildPlan,
  onEvaluate,
  onAcknowledge,
  onStart,
  planStatus,
  preflightStatus,
  acknowledged,
  preflight,
  fieldBoundary,
}: {
  profile: AgricultureMissionProfile;
  values: AgriculturePlannerValues;
  onProfileChange: (patch: Partial<AgricultureMissionProfile>) => void;
  onChange: (patch: Partial<AgriculturePlannerValues>) => void;
  disabled: boolean;
  onBuildPlan: () => void;
  onEvaluate: () => void;
  onAcknowledge: () => void;
  onStart: () => void;
  planStatus: string | null;
  preflightStatus: string | null;
  acknowledged: boolean;
  preflight: AgriculturePreflightSnapshot | null;
  fieldBoundary?: AgricultureLonLat[] | null;
}) {
  return (
    <Formik
      enableReinitialize
      initialValues={toFormValues(values, profile)}
      validationSchema={agriculturePlannerSchema}
      validateOnMount
      onSubmit={() => {
        onBuildPlan();
      }}
    >
      {({
        values: formValues,
        errors,
        touched,
        handleBlur,
        setFieldValue,
        isValid,
        submitCount,
      }) => {
        const showError = (field: keyof AgriculturePlannerFormValues) =>
          Boolean((touched[field] || submitCount > 0) && errors[field]);
        const fieldError = (field: keyof AgriculturePlannerFormValues) =>
          showError(field) ? String(errors[field]) : undefined;

        const syncNumber = (
          field: keyof AgriculturePlannerFormValues,
          raw: string,
          apply: (n: number) => void,
        ) => {
          const n = Number(raw);
          void setFieldValue(field, Number.isFinite(n) ? n : raw, true);
          if (Number.isFinite(n)) apply(n);
        };

        return (
          <Stack
            spacing={1.5}
            component={Form}
            aria-labelledby="agri-planner-form-title"
            noValidate
          >
            <Typography id="agri-planner-form-title" variant="subtitle1">
              Survey parameters
            </Typography>
            <Stack
              direction="row"
              spacing={1}
              flexWrap="wrap"
              useFlexGap
              aria-label="Survey goal templates"
            >
              {AGRICULTURE_PLANNER_TEMPLATES.map(({ label, patch }) => (
                <Chip
                  key={label}
                  clickable
                  label={label}
                  onClick={() => {
                    const { altitude, rowSpacing, ...profilePatch } = patch;
                    onProfileChange(profilePatch);
                    onChange({ altitude, rowSpacing });
                  }}
                  sx={{ minHeight: 44 }}
                />
              ))}
            </Stack>
            <AgricultureGeometryMapEditor
              boundary={fieldBoundary ?? null}
              exclusionZones={values.exclusionZones.flatMap((zone) => {
                const geometry = zone.geometry as
                  | { type?: string; coordinates?: unknown }
                  | undefined;
                return geometry?.type === "Polygon" && Array.isArray(geometry.coordinates)
                  ? [geometry.coordinates[0] as AgricultureLonLat[]]
                  : [];
              })}
              onExclusionZone={(ring) =>
                onChange({
                  exclusionZones: [
                    ...values.exclusionZones,
                    { geometry: { type: "Polygon", coordinates: [[...ring, ring[0]]] } },
                  ],
                })
              }
              onPointPick={(kind, point) => onChange({ [kind]: `${point[0]}, ${point[1]}` })}
            />
            <AgriculturePlannerParameterFields
              formValues={formValues}
              values={values}
              profile={profile}
              showError={showError}
              fieldError={fieldError}
              handleBlur={handleBlur}
              syncNumber={syncNumber}
              isValid={isValid}
              onChange={onChange}
              onProfileChange={onProfileChange}
            />
            <AgriculturePlannerAdvancedSection values={values} onChange={onChange} />
            <AgriculturePlannerLaunchActions
              preflight={preflight}
              disabled={disabled}
              isValid={isValid}
              onEvaluate={onEvaluate}
              onAcknowledge={onAcknowledge}
              onStart={onStart}
              planStatus={planStatus}
              preflightStatus={preflightStatus}
              acknowledged={acknowledged}
            />
          </Stack>
        );
      }}
    </Formik>
  );
}
