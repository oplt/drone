import { useCallback, useMemo, useState } from "react";
import { mapDrawToolToShapeMode, type MapDrawToolMode } from "../../../../shared/maps";
import type { FlatDrawResult } from "../../../../shared/maps/adapters/MapLibreMap";
import { createFlatBoundaryDrawBridge } from "../../../../shared/maps/utils/flatBoundaryDrawBridge";
import { useMissionMapRuntime } from "../../../../shared/maps/hooks/useMissionMapRuntime";
import { stripClosedRing, computeRingMapViewport, type LonLat } from "../../../agriculture/fields";
import type { LatLng } from "../../../../shared/utils/extractLatLng";
import type { Waypoint } from "../../../agriculture/surveys/workflow";
import { frontendLogger } from "../../../../shared/logging";

export function usePhotogrammetryMap({
  apiBase,
  droneConnected,
  telemetry,
  activeFlightId,
  fieldBorder,
  setFieldBorder,
  setSelectedFieldId,
  waypoints,
  setWaypoints,
  alt,
  drawMode,
  setDrawMode,
  addError,
  onBoundaryDrawStarted,
  resetBoundaryDrawSession,
}: {
  apiBase: string;
  droneConnected: boolean;
  telemetry: unknown;
  activeFlightId: string | null;
  fieldBorder: LonLat[] | null;
  setFieldBorder: (border: LonLat[] | null) => void;
  setSelectedFieldId: (id: number | null) => void;
  waypoints: Waypoint[];
  setWaypoints: React.Dispatch<React.SetStateAction<Waypoint[]>>;
  alt: number;
  drawMode: import("../../../../shared/maps").DrawMode;
  setDrawMode: (mode: import("../../../../shared/maps").DrawMode) => void;
  addError: (message: string) => void;
  onBoundaryDrawStarted?: () => void;
  resetBoundaryDrawSession?: () => void;
}) {
  const flatBoundaryDraw = useMemo(
    () => createFlatBoundaryDrawBridge({ setFieldBorder, setSelectedFieldId, onBoundaryDrawStarted }),
    [onBoundaryDrawStarted, setFieldBorder, setSelectedFieldId],
  );
  const mapRuntime = useMissionMapRuntime({
    apiBase,
    droneConnected,
    telemetry,
    activeFlightId,
    onAutoStartVideoError: addError,
    onLocationError: (error) => {
      const message = error.code === error.PERMISSION_DENIED
        ? "Location access denied. Using default map center."
        : error.message || "Could not determine current location. Using default map center.";
      frontendLogger.warn("frontend", message, { code: error.code });
      if (error.code !== error.PERMISSION_DENIED) addError(message);
      return message;
    },
  });
  const { setCenter, setMapZoom } = mapRuntime;
  const [fieldFocusViewport, setFieldFocusViewport] = useState<{
    center: LatLng;
    zoom: number;
    ring: LonLat[];
    token: number;
  } | null>(null);

  const focusFieldRing = useCallback((ring: LonLat[]) => {
    const viewport = computeRingMapViewport(ring);
    if (!viewport) return;
    setCenter(viewport.center);
    setMapZoom(viewport.zoom);
    setFieldFocusViewport({ ...viewport, ring, token: Date.now() });
  }, [setCenter, setMapZoom]);

  const handleDrawingToolSelection = useCallback((toolMode: MapDrawToolMode) => {
    resetBoundaryDrawSession?.();
    setDrawMode(mapDrawToolToShapeMode(toolMode));
  }, [resetBoundaryDrawSession, setDrawMode]);

  const handleDrawComplete = useCallback((result: FlatDrawResult) => {
    if (result.type === "point") {
      const [lon, lat] = result.coordinates;
      setWaypoints((previous) => [...previous, { lat, lon, alt }]);
    } else if (result.type === "polygon" || result.type === "polyline") {
      const ring = stripClosedRing(result.coordinates.map(([lon, lat]) => [lon, lat] as LonLat));
      if (ring.length >= 3) {
        setFieldBorder(ring);
        setSelectedFieldId(null);
      }
    }
    setDrawMode("none");
  }, [alt, setDrawMode, setFieldBorder, setSelectedFieldId, setWaypoints]);

  return {
    ...mapRuntime,
    mapCenter: fieldFocusViewport?.center ?? mapRuntime.droneCenter ?? mapRuntime.userCenter ?? mapRuntime.center,
    mapZoom: fieldFocusViewport?.zoom ?? mapRuntime.mapZoom,
    fieldFocusRequest: fieldFocusViewport ? { ring: fieldFocusViewport.ring, token: fieldFocusViewport.token } : null,
    fieldBoundaryForMap: fieldBorder && fieldBorder.length >= 3 ? fieldBorder : null,
    focusFieldRing,
    handleDrawingToolSelection,
    handleDrawComplete,
    onBoundaryDrawStarted: flatBoundaryDraw.onBoundaryDrawStarted,
    onBoundaryDrawProgress: flatBoundaryDraw.onBoundaryDrawProgress,
    handleMapPick: (point: LatLng) => setWaypoints((previous) => [...previous, { lat: point.lat, lon: point.lng, alt }]),
    drawMode,
    waypoints,
  };
}
