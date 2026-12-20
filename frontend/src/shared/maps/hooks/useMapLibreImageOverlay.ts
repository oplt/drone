import { useEffect } from "react";
import type { ImageSource } from "maplibre-gl";
import type { MapLibreMapRefs } from "./useMapLibreMapRefs";
import type { MapImageOverlay } from "../adapters/maplibre/maplibreMapTypes";

const sourceId = "field-image-overlay";
const layerId = "field-image-overlay-raster";

export function useMapLibreImageOverlay(refs: MapLibreMapRefs, image: MapImageOverlay | null) {
  useEffect(() => {
    const map = refs.mapRef.current;
    if (!map) return;
    const sync = () => {
      if (!map.isStyleLoaded()) return;
      if (!image) {
        if (map.getLayer(layerId)) map.removeLayer(layerId);
        if (map.getSource(sourceId)) map.removeSource(sourceId);
        return;
      }
      const { west, east, north, south } = image.bounds;
      if (![west, east, north, south].every(Number.isFinite) || west >= east || south >= north) return;
      const coordinates: [[number, number], [number, number], [number, number], [number, number]] = [
        [west, north], [east, north], [east, south], [west, south],
      ];
      const existing = map.getSource(sourceId) as ImageSource | undefined;
      if (existing) existing.updateImage({ url: image.url, coordinates });
      else map.addSource(sourceId, { type: "image", url: image.url, coordinates });
      if (!map.getLayer(layerId)) {
        map.addLayer({ id: layerId, type: "raster", source: sourceId, paint: { "raster-opacity": 0.7 } },
          map.getLayer("mission-overlays-fill") ? "mission-overlays-fill" : undefined);
      }
    };
    if (map.loaded()) sync();
    else map.once("load", sync);
    return () => { map.off("load", sync); };
  }, [refs, image]);
}
