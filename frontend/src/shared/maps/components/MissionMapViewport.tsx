import type { ComponentProps, ReactNode } from "react";
import { Box, CircularProgress, Typography } from "@mui/material";
import MapLibreMap from "../adapters/MapLibreMapLazy";

type MapLibreMapProps = ComponentProps<typeof MapLibreMap>;

export function MissionMapViewport({
  loadingLocation,
  loadingLocationLabel = "Loading your location...",
  mapLibreMapProps,
  overlay,
}: {
  loadingLocation: boolean;
  loadingLocationLabel?: string;
  mapLibreMapProps: MapLibreMapProps;
  overlay?: ReactNode;
}) {
  if (loadingLocation) {
    return (
      <Box sx={{ width: "100%", height: 400, display: "flex", alignItems: "center", justifyContent: "center", bgcolor: "background.paper" }}>
        <CircularProgress />
        <Typography sx={{ ml: 2 }}>{loadingLocationLabel}</Typography>
      </Box>
    );
  }

  return (
    <Box sx={{ position: "relative" }}>
      <MapLibreMap {...mapLibreMapProps} />
      {overlay ? <Box sx={{ position: "absolute", inset: 0, pointerEvents: "none", "& > *": { pointerEvents: "auto" } }}>{overlay}</Box> : null}
    </Box>
  );
}
