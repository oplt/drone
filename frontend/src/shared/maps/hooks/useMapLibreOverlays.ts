import { useEffect } from "react";
import { syncMapLibreOverlays } from "../adapters/maplibre/maplibreOverlays";
import type {
  FlatDrawMode,
  LonLat,
  SavedFieldBoundary,
  MapZone,
} from "../adapters/maplibre/maplibreMapTypes";
import type { MapLibreMapRefs } from "./useMapLibreMapRefs";

type UseMapLibreOverlaysArgs = {
  refs: MapLibreMapRefs;
  drawMode: FlatDrawMode;
  savedFields: SavedFieldBoundary[];
  selectedFieldId: number | null;
  fieldBoundary: LonLat[] | null;
  drawnBoundarySelected: boolean;
  exclusionZones: LonLat[][];
  plannedRoute: LonLat[] | null;
  irrigationZones: MapZone[];
};

export function useMapLibreOverlays({
  refs,
  drawMode,
  savedFields,
  selectedFieldId,
  fieldBoundary,
  drawnBoundarySelected,
  exclusionZones,
  plannedRoute,
  irrigationZones,
}: UseMapLibreOverlaysArgs) {
  useEffect(() => {
    const map = refs.mapRef.current;
    if (!map) return;

    const updateOverlays = () => {
      syncMapLibreOverlays(map, {
        drawMode,
        savedFields,
        selectedFieldId,
        fieldBoundary,
        drawnBoundarySelected,
        exclusionZones,
        plannedRoute,
        irrigationZones,
      });
    };

    if (map.loaded()) updateOverlays();
    else map.once("load", updateOverlays);
  }, [
    refs,
    drawMode,
    exclusionZones,
    fieldBoundary,
    plannedRoute,
    irrigationZones,
    savedFields,
    selectedFieldId,
    drawnBoundarySelected,
  ]);
}
