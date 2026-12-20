import { useMemo, type ReactNode } from "react";
import { Box, Button } from "@mui/material";
import type { FieldFeature } from "../../../agriculture/fields";
import { MissionMapViewport } from "../../../../shared/maps";
import { MissionVideoPanel } from "../../../flight/runtime";
import {
  MapDrawToolsOverlay,
  MissionMapBoundaryPrompt,
  MissionSurveyCameraSection,
} from "../../../agriculture/surveys/workflow";
import type { usePhotogrammetryPage } from "../hooks/usePhotogrammetryPage";

type PageVm = ReturnType<typeof usePhotogrammetryPage>;

export function PhotogrammetryMapColumn({
  vm,
  onSelectField,
  setupContent,
}: {
  vm: PageVm;
  onSelectField: (field: FieldFeature) => void;
  setupContent: ReactNode;
}) {
  const { apiBase, map, mission, exclusionZones, fieldBorder, borderEditor } = vm;
  const savedFields = useMemo(
    () => vm.fields.map(({ id, name, ring }) => ({ id, name, ring })),
    [vm.fields],
  );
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
      layoutStorageKey="mission-layout:photogrammetry"
      setupSubtitle="Field boundary, grid parameters, and photogrammetry profile"
      video={
        <MissionVideoPanel
          embedded
          title="Survey Camera"
          imgAlt="Photogrammetry camera stream"
          disconnectedMessage="Connect the drone to view the photogrammetry stream."
          frameHeight={360}
          apiBase={apiBase}
          streamKey={map.streamKey}
          videoToken={map.videoToken}
          startingVideo={map.startingVideo}
          videoError={map.videoError}
          videoRetryCount={map.videoRetryCount}
          droneConnected={vm.droneConnected}
          telemetry={vm.telemetry}
          missionLabel={vm.missionStatus?.mission_name ?? "PhotoGrammetry Mission"}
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
    />
  );
}
