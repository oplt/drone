import { useCallback } from "react";
import { getApiBaseUrl } from "../../../../app/config/env";
import { getToken } from "../../../platform/session";
import { useErrors } from "../../../../shared/hooks/useErrors";
import { useNotice } from "../../../../shared/ui/NoticeContext";
import { useMissionWebsocketRuntime } from "../../../flight/runtime";
import {
  useGeofenceLayers,
  FIELD_WORKFLOW_SCOPES,
} from "../../../agriculture/fields";
import {
  useWorkflowFieldBoundary,
  type MissionStatus,
} from "../../../agriculture/surveys/workflow";
import { usePhotogrammetryMap } from "./usePhotogrammetryMap";
import { usePhotogrammetryMapping } from "./usePhotogrammetryMapping";
import { usePhotogrammetryMission } from "./usePhotogrammetryMission";

export function usePhotogrammetryPage() {
  const { errors, addError, clearErrors, dismissError } = useErrors();
  const { notify } = useNotice();

  const API_BASE_CLEAN = getApiBaseUrl();

  const fieldBoundary = useWorkflowFieldBoundary({
    workflowScope: FIELD_WORKFLOW_SCOPES.photogrammetry,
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
  } = useMissionWebsocketRuntime<MissionStatus>({
    apiBase: API_BASE_CLEAN,
    getTokenFn: getToken,
    onError: addError,
    alwaysConnect: true,
  });

  const mission = usePhotogrammetryMission({
    fieldBorder: fieldBoundary.fieldBorder,
    addError,
    clearErrors,
    setPendingFlightId,
  });

  const map = usePhotogrammetryMap({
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

  const ensureFieldForMapping = useCallback(
    async (options?: { announce?: boolean }) => {
      if (!fieldBoundary.fieldBorder || fieldBoundary.fieldBorder.length < 3) {
        throw new Error(
          "Draw a field polygon (min 3 points) before continuing.",
        );
      }
      if (!fieldBoundary.fieldName.trim()) {
        throw new Error("Please enter a field name before continuing.");
      }

      const data = await fieldBoundary.createFieldRecord({
        name: fieldBoundary.fieldName.trim(),
        coordinates: fieldBoundary.fieldBorder,
        metadata: {},
      });
      fieldBoundary.setSelectedFieldId(data?.id ?? null);

      if (options?.announce ?? true) {
        notify(`Saved field "${data.name}" (id=${data.id})`, "success");
      }

      return data;
    },
    [fieldBoundary, notify],
  );

  const mapping = usePhotogrammetryMapping({
    selectedFieldId: fieldBoundary.selectedFieldId,
    setSelectedFieldId: fieldBoundary.setSelectedFieldId,
    fieldBorder: fieldBoundary.fieldBorder,
    fieldName: fieldBoundary.fieldName,
    ensureFieldForMapping,
    addError,
  });

  const selectField = (field: import("../../../agriculture/fields").FieldFeature) => {
    fieldBoundary.selectField(field);
    map.focusFieldRing(field.ring);
  };

  return {
    apiBase: API_BASE_CLEAN,
    errors,
    addError,
    dismissError,
    clearErrors,
    droneConnected,
    wsConnected,
    missionStatus,
    activeFlightId,
    telemetry,
    exclusionZones,
    mission,
    map,
    mapping,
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
