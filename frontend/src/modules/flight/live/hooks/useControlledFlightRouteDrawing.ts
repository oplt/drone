import { useCallback, useState } from "react";
import type { RouteDrawMode } from "../../../../shared/maps";
import type { LatLng } from "../../../../shared/utils/extractLatLng";

export function useControlledFlightRouteDrawing() {
  const [drawMode, setDrawMode] = useState<RouteDrawMode>("point");
  const [drawnPoints, setDrawnPoints] = useState<LatLng[]>([]);

  const onMapPick = useCallback((point: LatLng) => {
    if (drawMode === "none") return;
    setDrawnPoints((previous) => [...previous, point]);
  }, [drawMode]);

  const undo = useCallback(() => {
    setDrawnPoints((previous) => previous.slice(0, -1));
  }, []);

  return { drawMode, setDrawMode, drawnPoints, onMapPick, undo };
}
