import { Paper, Stack, Typography } from "@mui/material";
import { ErrorAlerts } from "../../../../shared/ui/ErrorAlerts";
import { MissionStatusChips, MissionVideoPanel } from "../../runtime";
import type { ControlledFlightPageSession } from "../hooks/useControlledFlightPageSession";
import { ControlledFlightControlsColumn } from "./ControlledFlightControlsColumn";
import { ControlledFlightMapColumn } from "./ControlledFlightMapColumn";

export function ControlledFlightPageMainSection({ session }: { session: ControlledFlightPageSession }) {
  const {
    apiBase, errors, dismissError, clearErrors, runtime, drawing, mapCenter,
    video, videoToken, userCenter, loadingLocation, droneCenter,
  } = session;

  return (
    <Paper sx={{ width: "100%", p: 3, borderRadius: 3, backgroundColor: "background.paper", border: "1px solid", borderColor: "divider" }}>
      <Stack direction={{ xs: "column", md: "row" }} alignItems={{ xs: "flex-start", md: "center" }} justifyContent="space-between" sx={{ mb: 2 }} spacing={2}>
        <div>
          <Typography variant="h5">Controlled Flight Operations</Typography>
          <Typography variant="body2" sx={{ color: "text.secondary" }}>
            Connect to the drone, run preflight checks, and fly manually with keyboard or on-screen controls.
          </Typography>
        </div>
        <MissionStatusChips droneConnected={runtime.droneConnected} wsConnected={runtime.wsConnected} />
      </Stack>
      <ErrorAlerts errors={errors} onDismiss={dismissError} onClearAll={clearErrors} />
      <Stack direction={{ xs: "column", md: "row" }} spacing={3} sx={{ mb: 3 }}>
        <Stack sx={{ flex: 1, minHeight: 200 }} spacing={2}>
          <MissionVideoPanel
            title="Flight Camera"
            imgAlt="Pilot camera stream"
            disconnectedMessage="Connect the drone to view the live camera stream."
            apiBase={apiBase}
            streamKey={video.streamKey}
            videoToken={videoToken}
            startingVideo={video.startingVideo}
            videoError={video.videoError}
            videoRetryCount={video.videoRetryCount}
            droneConnected={runtime.droneConnected}
            telemetry={runtime.telemetry}
            onVideoError={video.handleVideoError}
            onVideoLoad={video.handleVideoLoad}
            onRetry={video.handleVideoRetry}
          />
          <ControlledFlightMapColumn
            loadingLocation={loadingLocation}
            mapCenter={mapCenter}
            drawMode={drawing.drawMode}
            onDrawModeChange={drawing.setDrawMode}
            onMapPick={drawing.onMapPick}
            onUndo={drawing.undo}
            drawnPoints={drawing.drawnPoints}
            droneCenter={droneCenter}
            userCenter={userCenter}
          />
        </Stack>
        <ControlledFlightControlsColumn session={session} />
      </Stack>
    </Paper>
  );
}
