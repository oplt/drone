import { useState } from "react";
import { useMissionCommandMetrics } from "../../../modules/flight/runtime";
import { useDroneCenter } from "./useDroneCenter";
import { useUserLocation } from "./useUserLocation";
import { useMissionVideoStreamState } from "./useMissionVideoStreamState";
import { DEFAULT_MISSION_MAP_CENTER, DEFAULT_MISSION_MAP_ZOOM } from "../config/missionMapDefaults";

export function useMissionMapRuntime({
  apiBase,
  droneConnected,
  telemetry,
  activeFlightId,
  onAutoStartVideoError,
  onLocationError,
}: {
  apiBase: string;
  droneConnected: boolean;
  telemetry: unknown;
  activeFlightId: string | null;
  onAutoStartVideoError: (message: string) => void;
  onLocationError: (error: GeolocationPositionError) => string;
}) {
  const [center, setCenter] = useState(DEFAULT_MISSION_MAP_CENTER);
  const [mapZoom, setMapZoom] = useState(DEFAULT_MISSION_MAP_ZOOM);
  const [followEnabled, setFollowEnabled] = useState(true);
  const [selectedWaypointIndex, setSelectedWaypointIndex] = useState<number | null>(null);
  const droneCenter = useDroneCenter(telemetry);
  const { heading, armed } = useMissionCommandMetrics(telemetry);
  const { userCenter, loadingLocation } = useUserLocation({ onLocationError });
  const videoStream = useMissionVideoStreamState({
    apiBase,
    activeFlightId,
    droneReady: droneConnected,
    droneConnected,
    onAutoStartVideoError,
  });

  return {
    center,
    setCenter,
    mapZoom,
    setMapZoom,
    followEnabled,
    setFollowEnabled,
    selectedWaypointIndex,
    setSelectedWaypointIndex,
    loadingLocation,
    droneCenter,
    heading,
    armed,
    userCenter,
    streamKey: videoStream.streamKey,
    setStreamKey: videoStream.setStreamKey,
    videoToken: videoStream.videoToken,
    startingVideo: videoStream.startingVideo,
    videoError: videoStream.videoError,
    videoRetryCount: videoStream.videoRetryCount,
    handleVideoError: videoStream.handleVideoError,
    handleVideoLoad: videoStream.handleVideoLoad,
    handleVideoRetry: videoStream.handleVideoRetry,
  };
}
