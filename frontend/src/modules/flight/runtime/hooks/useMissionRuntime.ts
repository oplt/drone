import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { getSessionMarker } from "../../../platform/session";
import type {
  MissionLifecycleEvent,
  MissionRuntimeFacade,
  MissionStatusPayload,
  RuntimeConnectionState,
} from "../types";
import { useMissionStatusPolling } from "./useMissionStatusPolling";
import { useTelemetryStream } from "./useTelemetryStream";
import {
  parseAgricultureEvent,
  type AgricultureEvent,
} from "../../../agriculture/runtime";

export function useMissionRuntime<TStatus extends MissionStatusPayload>({
  onError,
  alwaysConnect = false,
}: {
  onError: (message: string) => void;
  alwaysConnect?: boolean;
}): MissionRuntimeFacade<TStatus> {
  const [pendingFlightId, setPendingFlightIdState] = useState<string | null>(
    null,
  );
  const pendingFlightClearTimerRef = useRef<number | null>(null);
  const [latestLifecycleMessage, setLatestLifecycleMessage] =
    useState<MissionLifecycleEvent | null>(null);
  const [agricultureEvent, setAgricultureEvent] =
    useState<AgricultureEvent | null>(null);
  const [agricultureEventSequenceGap, setAgricultureEventSequenceGap] =
    useState(false);
  const lastAgricultureSequence = useRef<number | null>(null);

  const { status: missionStatus, activeFlightId: polledActiveFlightId } =
    useMissionStatusPolling<TStatus>({
      lifecycleMessage: latestLifecycleMessage,
      onError,
    });

  const activeFlightId = polledActiveFlightId ?? pendingFlightId;
  const sessionPresent = Boolean(getSessionMarker());

  const setPendingFlightId = useCallback((flightId: string | null) => {
    if (pendingFlightClearTimerRef.current !== null) {
      window.clearTimeout(pendingFlightClearTimerRef.current);
      pendingFlightClearTimerRef.current = null;
    }

    setPendingFlightIdState(flightId);

    if (flightId) {
      pendingFlightClearTimerRef.current = window.setTimeout(() => {
        setPendingFlightIdState((current) =>
          current === flightId ? null : current,
        );
        pendingFlightClearTimerRef.current = null;
      }, 30_000);
    }
  }, []);

  const wsEnabled = alwaysConnect
    ? sessionPresent && Boolean(missionStatus)
    : Boolean(
        sessionPresent &&
        (missionStatus?.orchestrator?.drone_connected ||
          missionStatus?.telemetry?.running ||
          activeFlightId),
      );

  const {
    telemetry,
    isConnected: wsConnected,
    error: telemetryError,
    reconnect,
    disconnect,
    reconnectAttempt,
  } = useTelemetryStream({
    enabled: wsEnabled,
    onMessage: (message) => {
      if (
        message &&
        typeof message === "object" &&
        "type" in message &&
        message.type === "mission_lifecycle"
      ) {
        setLatestLifecycleMessage(message as MissionLifecycleEvent);
      }
      const event = parseAgricultureEvent(message);
      if (event) {
        if (
          typeof event.sequence === "number" &&
          lastAgricultureSequence.current != null &&
          event.sequence > lastAgricultureSequence.current + 1
        )
          setAgricultureEventSequenceGap(true);
        if (typeof event.sequence === "number")
          lastAgricultureSequence.current = event.sequence;
        setAgricultureEvent(event);
      }
    },
  });

  const connection: RuntimeConnectionState = useMemo(() => {
    if (!wsEnabled) return "offline";
    if (wsConnected) return "online";
    if (telemetryError?.includes("Max reconnection")) return "offline";
    if (telemetryError || reconnectAttempt > 0) return "degraded";
    return "connecting";
  }, [reconnectAttempt, telemetryError, wsConnected, wsEnabled]);

  const droneConnected = Boolean(
    missionStatus?.orchestrator?.drone_connected ||
    missionStatus?.telemetry?.source_connected,
  );

  useEffect(
    () => () => {
      if (pendingFlightClearTimerRef.current !== null) {
        window.clearTimeout(pendingFlightClearTimerRef.current);
      }
    },
    [],
  );

  return {
    missionStatus,
    activeFlightId,
    setPendingFlightId,
    telemetry,
    connection,
    wsConnected,
    droneConnected,
    telemetryError,
    reconnect,
    disconnect,
    agricultureEvent,
    agricultureEventSequenceGap,
  };
}

export default useMissionRuntime;
