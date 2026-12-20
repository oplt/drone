import ChangeHistoryOutlinedIcon from "@mui/icons-material/ChangeHistoryOutlined";
import CropSquareOutlinedIcon from "@mui/icons-material/CropSquareOutlined";
import DeleteOutlineOutlinedIcon from "@mui/icons-material/DeleteOutlineOutlined";
import GestureOutlinedIcon from "@mui/icons-material/GestureOutlined";
import PanToolAltOutlinedIcon from "@mui/icons-material/PanToolAltOutlined";
import PentagonOutlinedIcon from "@mui/icons-material/PentagonOutlined";
import PlaceOutlinedIcon from "@mui/icons-material/PlaceOutlined";
import RadioButtonUncheckedOutlinedIcon from "@mui/icons-material/RadioButtonUncheckedOutlined";
import ShowChartIcon from "@mui/icons-material/ShowChart";
import { Box, IconButton, Paper, Tooltip, useMediaQuery, useTheme } from "@mui/material";
import { useState, type ReactNode } from "react";
import type { ShapeDrawMode } from "../utils/drawingShapes";

const DRAW_TOOLS: Record<ShapeDrawMode, { label: string; icon: ReactNode }> = {
  polygon: { label: "Polygon", icon: <PentagonOutlinedIcon fontSize="small" /> },
  triangle: { label: "Triangle", icon: <ChangeHistoryOutlinedIcon fontSize="small" /> },
  polyline: { label: "Line", icon: <ShowChartIcon fontSize="small" /> },
  point: { label: "Point", icon: <PlaceOutlinedIcon fontSize="small" /> },
  rectangle: { label: "Rectangle", icon: <CropSquareOutlinedIcon fontSize="small" /> },
  circle: { label: "Circle", icon: <RadioButtonUncheckedOutlinedIcon fontSize="small" /> },
  freehand: { label: "Freehand", icon: <GestureOutlinedIcon fontSize="small" /> },
  none: { label: "Select", icon: <PanToolAltOutlinedIcon fontSize="small" /> },
};

const DEFAULT_TOOLS: ShapeDrawMode[] = [
  "polygon", "triangle", "polyline", "point", "rectangle", "circle", "none",
];

export function MapDrawToolbar({
  mode,
  tools = DEFAULT_TOOLS,
  onModeChange,
  resolveDrawMode = (tool) => tool,
  onDelete,
  deleteDisabled = false,
  deleteLabel = "Delete selected drawing or latest waypoint",
}: {
  mode: ShapeDrawMode;
  tools?: ShapeDrawMode[];
  onModeChange: (mode: ShapeDrawMode) => void;
  resolveDrawMode?: (tool: ShapeDrawMode) => ShapeDrawMode;
  onDelete: () => void;
  deleteDisabled?: boolean;
  deleteLabel?: string;
}) {
  const theme = useTheme();
  const horizontal = useMediaQuery(theme.breakpoints.down("md"));
  const [lastTool, setLastTool] = useState<ShapeDrawMode>(mode);
  const selectedTool = resolveDrawMode(lastTool) === mode ? lastTool : mode;

  return (
    <Paper
      variant="mapOverlay"
      role="toolbar"
      aria-label="Map drawing tools"
      sx={{
        position: "absolute",
        zIndex: 1300,
        pointerEvents: "auto",
        display: "flex",
        flexDirection: horizontal ? "row" : "column",
        alignItems: "center",
        gap: 0.375,
        p: 0.625,
        maxHeight: horizontal ? "none" : "calc(100% - 20px)",
        maxWidth: horizontal ? "calc(100% - 24px)" : "none",
        overflowX: horizontal ? "auto" : "hidden",
        overflowY: horizontal ? "hidden" : "auto",
        scrollbarWidth: "thin",
        bgcolor: theme.palette.mode === "dark" ? "rgba(23, 26, 32, 0.94)" : "rgba(255, 255, 255, 0.94)",
        borderColor: theme.palette.mode === "dark" ? "rgba(255, 255, 255, 0.18)" : "rgba(23, 26, 32, 0.13)",
        backdropFilter: "blur(12px)",
        boxShadow: "0 8px 28px rgba(0, 0, 0, 0.18)",
        borderRadius: 2.5,
        ...(horizontal
          ? {
              left: "50%",
              bottom: "calc(12px + env(safe-area-inset-bottom, 0px))",
              transform: "translateX(-50%)",
            }
          : { left: 10, top: "50%", transform: "translateY(-50%)" }),
      }}
    >
      {tools.map((tool) => {
        const selected = selectedTool === tool;
        const { label, icon } = DRAW_TOOLS[tool];
        return (
          <Tooltip key={tool} title={label} placement={horizontal ? "top" : "right"} arrow>
            <IconButton
              aria-label={label}
              aria-pressed={selected}
              onClick={() => {
                setLastTool(tool);
                onModeChange(resolveDrawMode(tool));
              }}
              sx={{
                width: 42,
                height: 42,
                flexShrink: 0,
                borderRadius: 1.75,
                color: selected ? "primary.contrastText" : "text.primary",
                bgcolor: selected ? "primary.main" : "transparent",
                "&:hover": { bgcolor: selected ? "primary.dark" : "action.hover" },
                "&:focus-visible": {
                  outline: "2px solid",
                  outlineColor: "primary.main",
                  outlineOffset: 2,
                },
              }}
            >
              {icon}
            </IconButton>
          </Tooltip>
        );
      })}
      <Box
        aria-hidden="true"
        sx={{
          flexShrink: 0,
          width: horizontal ? "1px" : 24,
          height: horizontal ? 24 : "1px",
          bgcolor: "divider",
          mx: horizontal ? 0.375 : 0,
          my: horizontal ? 0 : 0.375,
        }}
      />
      <Tooltip title={deleteLabel} placement={horizontal ? "top" : "right"} arrow>
        <span>
          <IconButton
            aria-label={deleteLabel}
            onClick={onDelete}
            disabled={deleteDisabled}
            sx={{
              width: 42,
              height: 42,
              borderRadius: 1.75,
              color: "error.main",
              "&:hover": { bgcolor: "error.main", color: "error.contrastText" },
              "&:focus-visible": {
                outline: "2px solid",
                outlineColor: "error.main",
                outlineOffset: 2,
              },
            }}
          >
            <DeleteOutlineOutlinedIcon fontSize="small" />
          </IconButton>
        </span>
      </Tooltip>
    </Paper>
  );
}
