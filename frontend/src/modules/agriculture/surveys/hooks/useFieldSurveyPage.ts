import { useCallback, useState } from "react";
import { getApiBaseUrl } from "../../../../app/config/env";
import { getToken } from "../../../platform/session";
import { useErrors } from "../../../../shared/hooks/useErrors";
import { useMissionWebsocketRuntime } from "../../../flight/runtime";
import {
  useGeofenceLayers,
  FIELD_WORKFLOW_SCOPES,
  type FieldFeature,
} from "../../fields";
import {
  useWorkflowFieldBoundary,
  type MissionStatus,
} from "../workflow";
import { useFieldSurveyIrrigation } from "./useFieldSurveyIrrigation";
import { useFieldSurveyMap } from "./useFieldSurveyMap";
import { useFieldSurveyMission } from "./useFieldSurveyMission";

export function useFieldSurveyPage() {
  const [lastMissionId, setLastMissionId] = useState<string | null>(null);
  const { errors, addError, clearErrors, dismissError } = useErrors();
  const API_BASE_CLEAN = getApiBaseUrl();

  const toAbsoluteAssetUrl = useCallback(
    (url: string) => {
      if (/^https?:\/\//i.test(url)) return url;
      return `${API_BASE_CLEAN}${url.startsWith("/") ? "" : "/"}${url}`;
    },
    [API_BASE_CLEAN],
  );

  const fieldBoundary = useWorkflowFieldBoundary({
    workflowScope: FIELD_WORKFLOW_SCOPES.fieldSurvey,
    defaultFieldName: "Field A",
    addError,
  });

  const { exclusionZones } = useGeofenceLayers();

  const {
    missionStatus,
    activeFlightId,
    setPendingFlightId,
    telemetry,
    wsConnected,
    droneConnected,
    agricultureEvent,
    agricultureEventSequenceGap,
  } = useMissionWebsocketRuntime<MissionStatus>({
    apiBase: API_BASE_CLEAN,
    getTokenFn: getToken,
    onError: addError,
    alwaysConnect: true,
  });

  const trackedMissionId = activeFlightId ?? lastMissionId;
  const irrigation = useFieldSurveyIrrigation(trackedMissionId);

  const mission = useFieldSurveyMission({
    fieldBorder: fieldBoundary.fieldBorder,
    selectedFieldId: fieldBoundary.selectedFieldId,
    addError,
    clearErrors,
    setPendingFlightId,
    setLastMissionId,
    onMissionStarted: irrigation.resetIrrigationOnMissionStart,
  });

  const map = useFieldSurveyMap({
    apiBase: API_BASE_CLEAN,
    droneConnected,
    telemetry,
    activeFlightId,
    fieldBorder: fieldBoundary.fieldBorder,
    setFieldBorder: fieldBoundary.setFieldBorder,
    setSelectedFieldId: fieldBoundary.setSelectedFieldId,
    waypoints: mission.waypoints,
    setWaypoints: mission.setWaypoints,
    alt: mission.alt,
    drawMode: mission.drawMode,
    setDrawMode: mission.setDrawMode,
    addError,
    onBoundaryDrawStarted: fieldBoundary.shapePrompt.notifyBoundaryDrawStarted,
    resetBoundaryDrawSession: fieldBoundary.shapePrompt.resetBoundaryDrawSession,
  });

  const selectField = useCallback(
    (field: FieldFeature) => {
      fieldBoundary.selectField(field);
      map.focusFieldRing(field.ring);
    },
    [fieldBoundary, map],
  );

  return {
    apiBase: API_BASE_CLEAN,
    toAbsoluteAssetUrl,
    errors,
    addError,
    dismissError,
    clearErrors,
    droneConnected,
    wsConnected,
    missionStatus,
    activeFlightId,
    trackedMissionId,
    telemetry,
    agricultureEvent,
    agricultureEventSequenceGap,
    exclusionZones,
    mission,
    map,
    irrigation,
    fieldBoundary,
    ...fieldBoundary,
    handleSavedFieldSelect: (id: number | null) => {
      fieldBoundary.handleSavedFieldSelect(id);
      const field = fieldBoundary.fields.find((item) => item.id === id);
      if (field) map.focusFieldRing(field.ring);
    },
    focusSelectedField: () => {
      if (fieldBoundary.selectedField) map.focusFieldRing(fieldBoundary.selectedField.ring);
    },
    selectField,
    shapePrompt: fieldBoundary.shapePrompt,
  };
}
