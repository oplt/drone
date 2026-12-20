import { Box, Stack } from "@mui/material";
import { MapDrawToolbar, MissionMapViewport, routeToolToDrawMode, type RouteDrawMode } from "../../../../shared/maps";
import type { LatLng } from "../../../../shared/utils/extractLatLng";

type ControlledFlightMapColumnProps = {
  loadingLocation: boolean;
  mapCenter: LatLng;
  drawMode: RouteDrawMode;
  onDrawModeChange: (mode: RouteDrawMode) => void;
  onMapPick: (point: LatLng) => void;
  onUndo: () => void;
  drawnPoints: LatLng[];
  droneCenter: LatLng | null;
  userCenter: LatLng | null;
};

export function ControlledFlightMapColumn({
  loadingLocation,
  mapCenter,
  drawMode,
  onDrawModeChange,
  onMapPick,
  onUndo,
  drawnPoints,
  droneCenter,
  userCenter,
}: ControlledFlightMapColumnProps) {
  return (
    <Stack spacing={2}>
      <Box sx={{ borderRadius: 2, overflow: "hidden", border: "1px solid", borderColor: "divider" }}>
        <MissionMapViewport
          loadingLocation={loadingLocation}
          mapLibreMapProps={{
            center: mapCenter,
            zoom: 12,
            height: 400,
            waypoints: drawnPoints.map(({ lat, lng }) => ({ lat, lon: lng })),
            plannedRoute: drawnPoints.map(({ lat, lng }) => [lng, lat]),
            droneCenter,
            userCenter,
            onPickLatLng: onMapPick,
            drawMode,
            onDrawComplete: (result) => {
              if (result.type === "point") {
                onMapPick({ lat: result.coordinates[1], lng: result.coordinates[0] });
              }
            },
          }}
          overlay={
            <MapDrawToolbar
              mode={drawMode}
              onModeChange={onDrawModeChange}
              resolveDrawMode={routeToolToDrawMode}
              onDelete={onUndo}
              deleteDisabled={drawnPoints.length === 0}
            />
          }
        />
      </Box>
    </Stack>
  );
}
