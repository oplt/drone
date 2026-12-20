import { Box, Button, Stack, Typography } from "@mui/material";
import { useCallback, useState } from "react";
import { MapDrawToolbar, MissionMapViewport, routeToolToDrawMode, type RouteDrawMode } from "../../../shared/maps";
import type { AgricultureLonLat } from "../geometry";

type PickMode = "takeoff" | "landing" | null;

function openRing(ring: AgricultureLonLat[] | null): AgricultureLonLat[] {
  if (!ring?.length) return [];
  const first = ring[0];
  const last = ring[ring.length - 1];
  return ring.length > 1 && first[0] === last[0] && first[1] === last[1]
    ? ring.slice(0, -1)
    : [...ring];
}

export function AgricultureGeometryMapEditor({
  boundary,
  exclusionZones = [],
  onBoundaryChange,
  onExclusionZone,
  onPointPick,
  height = 360,
  focusRequestToken: externalFocusToken = 0,
}: {
  boundary: AgricultureLonLat[] | null;
  exclusionZones?: AgricultureLonLat[][];
  onBoundaryChange?: (ring: AgricultureLonLat[]) => void;
  onExclusionZone?: (ring: AgricultureLonLat[]) => void;
  onPointPick?: (kind: Exclude<PickMode, null>, point: AgricultureLonLat) => void;
  height?: number;
  focusRequestToken?: number;
}) {
  const [mode, setMode] = useState<RouteDrawMode>("none");
  const [drawingTarget, setDrawingTarget] = useState<"boundary" | "exclusion">("boundary");
  const [pickMode, setPickMode] = useState<PickMode>(null);
  const [focusToken, setFocusToken] = useState(0);
  const [mapCenter] = useState(() =>
    boundary?.[0]
      ? { lng: boundary[0][0], lat: boundary[0][1] }
      : { lng: 4.3517, lat: 50.8503 },
  );
  const hasVertices = openRing(boundary).length > 0;

  const startPolygon = (target: "boundary" | "exclusion") => {
    setPickMode(null);
    setDrawingTarget(target);
    setMode("polygon");
  };
  const acceptPolygon = useCallback((ring: AgricultureLonLat[]) => {
    if (drawingTarget === "boundary") onBoundaryChange?.(ring);
    else onExclusionZone?.(ring);
    setMode("none");
  }, [drawingTarget, onBoundaryChange, onExclusionZone]);
  const undoLastVertex = () => {
    if (!onBoundaryChange) return;
    onBoundaryChange(openRing(boundary).slice(0, -1));
  };

  return (
    <Stack spacing={1}>
      <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap>
        {onBoundaryChange && <Button variant={drawingTarget === "boundary" && mode === "polygon" ? "contained" : "outlined"} onClick={() => startPolygon("boundary")}>Draw field boundary</Button>}
        {onExclusionZone && <Button variant={drawingTarget === "exclusion" && mode === "polygon" ? "contained" : "outlined"} onClick={() => startPolygon("exclusion")}>Draw exclusion zone</Button>}
        {onPointPick && <>
          <Button variant={pickMode === "takeoff" ? "contained" : "outlined"} onClick={() => { setMode("none"); setPickMode("takeoff"); }}>Pick take-off</Button>
          <Button variant={pickMode === "landing" ? "contained" : "outlined"} onClick={() => { setMode("none"); setPickMode("landing"); }}>Pick landing</Button>
        </>}
        {onBoundaryChange && <>
          <Button disabled={!hasVertices} onClick={undoLastVertex}>Undo last point</Button>
          <Button color="warning" disabled={!hasVertices} onClick={() => { onBoundaryChange([]); setMode("none"); }}>Clear boundary</Button>
          <Button disabled={!boundary || boundary.length < 2} onClick={() => setFocusToken((token) => token + 1)}>Fit to boundary</Button>
        </>}
      </Stack>
      <Typography variant="caption" color="text.secondary">
        {pickMode ? `Select the ${pickMode} point on the map.` : mode === "polygon" ? "Click boundary points, then double-click the final point." : "Use the controls to draw or edit map geometry."}
      </Typography>
      <Box sx={{ borderRadius: 1, overflow: "hidden" }}>
        <MissionMapViewport
          loadingLocation={false}
          mapLibreMapProps={{
            center: mapCenter,
            zoom: 15,
            height,
            drawMode: mode,
            fieldBoundary: boundary,
            exclusionZones,
            focusRing: boundary && boundary.length >= 2 ? boundary : null,
            focusRequestToken: externalFocusToken + focusToken || undefined,
            onPickLatLng: (point) => {
              if (!pickMode || !onPointPick) return;
              onPointPick(pickMode, [point.lng, point.lat]);
              setPickMode(null);
            },
            onDrawComplete: (result) => {
              if (result.type === "polygon") acceptPolygon(result.coordinates);
            },
          }}
          overlay={<MapDrawToolbar mode={mode} onModeChange={setMode} resolveDrawMode={routeToolToDrawMode} onDelete={undoLastVertex} deleteLabel="Undo last boundary point" deleteDisabled={!hasVertices} />}
        />
      </Box>
    </Stack>
  );
}
