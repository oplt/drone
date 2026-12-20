import { useMemo, type ReactNode } from "react";
import { Box, Button } from "@mui/material";
import type { FieldFeature } from "../../fields";
import { MissionMapViewport } from "../../../../shared/maps";
import {
  MapDrawToolsOverlay,
  MissionMapBoundaryPrompt,
  MissionSurveyCameraSection,
} from "../workflow";
import { MissionVideoPanel } from "../../../flight/runtime";
import { VideoAnalysisPanel } from "../../../video-analysis";
import type { useFieldSurveyPage } from "../hooks/useFieldSurveyPage";

type PageVm = ReturnType<typeof useFieldSurveyPage>;

export function FieldSurveyMapColumn({
  vm,
  onSelectField,
  setupContent,
}: {
  vm: PageVm;
  onSelectField: (field: FieldFeature) => void;
  setupContent: ReactNode;
}) {
  const { apiBase, map, mission, exclusionZones, fieldBorder, borderEditor, toAbsoluteAssetUrl } = vm;
  const { irrigationZonePaths, irrigationZoneStyles } = vm.irrigation;
  const savedFields = useMemo(
    () => vm.fields.map(({ id, name, ring }) => ({ id, name, ring })),
    [vm.fields],
  );

  const imageUri = vm.irrigation.irrigationLayer?.tile_manifest?.image_uri;
  const bounds = vm.irrigation.overlayBounds;
  const irrigationImage = useMemo(() => imageUri && bounds
    ? { url: toAbsoluteAssetUrl(imageUri), bounds: { ...bounds } }
    : null, [imageUri, bounds, toAbsoluteAssetUrl]);
  const irrigationZones = useMemo(() => irrigationZonePaths.map(({ zone, path }) => ({
    ring: path.map(({ lng, lat }) => [lng, lat] as [number, number]),
    color: irrigationZoneStyles[zone.type]?.fillColor ?? "#d97706",
  })), [irrigationZonePaths, irrigationZoneStyles]);

  const deleteDrawing = () => {
    if (mission.drawMode !== "none") {
      mission.setDrawMode("none");
    } else if (fieldBorder?.length) {
      borderEditor.clearFieldBorder();
      vm.shapePrompt.closePrompt();
    } else {
      mission.setWaypoints((points) => points.slice(0, -1));
    }
  };

  return (
    <MissionSurveyCameraSection
      layoutStorageKey="mission-layout:field-survey"
      setupSubtitle="Field boundary, grid parameters, and route preview"
      video={
        <MissionVideoPanel
          embedded
          title="Survey Camera"
          imgAlt="Survey camera stream"
          disconnectedMessage="Connect the drone to view the survey stream."
          frameHeight={360}
          apiBase={apiBase}
          streamKey={map.streamKey}
          videoToken={map.videoToken}
          startingVideo={map.startingVideo}
          videoError={map.videoError}
          videoRetryCount={map.videoRetryCount}
          droneConnected={vm.droneConnected}
          telemetry={vm.telemetry}
          missionLabel={vm.missionStatus?.mission_name ?? "Grid Mission"}
          onVideoError={map.handleVideoError}
          onVideoLoad={map.handleVideoLoad}
          onRetry={map.handleVideoRetry}
        />
      }
      map={
        <Box sx={{ borderRadius: 2, overflow: "hidden", border: "1px solid", borderColor: "divider" }}>
          <MissionMapViewport
            loadingLocation={map.loadingLocation}
            mapLibreMapProps={{
              center: map.mapCenter,
              zoom: map.mapZoom,
              waypoints: mission.waypoints,
              fieldBoundary: map.fieldBoundaryForMap,
              savedFields,
              selectedFieldId: vm.selectedFieldId,
              onSavedFieldClick: (id) => {
                const field = vm.fields.find((item) => item.id === id);
                if (field) onSelectField(field);
              },
              plannedRoute: mission.plannedRoute,
              exclusionZones,
              irrigationImage,
              irrigationZones,
              droneCenter: map.droneCenter,
              followEnabled: map.followEnabled,
              selectedWaypointIndex: map.selectedWaypointIndex,
              onSelectWaypoint: map.setSelectedWaypointIndex,
              userCenter: map.userCenter,
              onPickLatLng: map.handleMapPick,
              drawMode: mission.drawMode,
              onDrawComplete: map.handleDrawComplete,
              onBoundaryDrawStarted: map.onBoundaryDrawStarted,
              onBoundaryDrawProgress: map.onBoundaryDrawProgress,
              onFieldBoundaryClick: vm.shapePrompt.handleFlatBoundaryClick,
              drawnBoundarySelected: vm.shapePrompt.flatBoundarySelected,
              height: 400,
              focusRing: map.fieldFocusRequest?.ring ?? null,
              focusRequestToken: map.fieldFocusRequest?.token,
            }}
            overlay={
              <>
                <MissionMapBoundaryPrompt variant="field" boundary={vm.fieldBoundary} />
                <MapDrawToolsOverlay
                  drawMode={mission.drawMode}
                  tools={["polygon", "rectangle", "select"]}
                  deleteDisabled={mission.drawMode === "none" && !fieldBorder?.length && !mission.waypoints.length}
                  onToolSelect={map.handleDrawingToolSelection}
                  onDelete={deleteDrawing}
                />
                <Button
                  size="small"
                  variant={map.followEnabled ? "contained" : "outlined"}
                  onClick={() => map.setFollowEnabled(!map.followEnabled)}
                  sx={{ position: "absolute", right: 12, bottom: 12 }}
                >
                  {map.followEnabled ? "Follow on" : "Follow off"}
                </Button>
              </>
            }
          />
        </Box>
      }
      setup={setupContent}
      videoAnalysis={
        <VideoAnalysisPanel
          embedded
          missionId={vm.trackedMissionId ?? vm.activeFlightId}
          fieldId={vm.selectedFieldId}
          flightActive={Boolean(vm.activeFlightId)}
          agricultureMode
        />
      }
    />
  );
}
