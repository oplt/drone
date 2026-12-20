import type { ShapeDrawMode } from "./drawingShapes";

export type MapDrawToolMode = "polygon" | "linestring" | "point" | "rectangle" | "circle" | "freehand" | "select";

export function mapDrawToolToShapeMode(tool: MapDrawToolMode): ShapeDrawMode {
  const modes: Record<MapDrawToolMode, ShapeDrawMode> = {
    polygon: "polygon", linestring: "polyline", point: "point",
    rectangle: "rectangle", circle: "circle", freehand: "freehand", select: "none",
  };
  return modes[tool];
}

export function isFlatDrawToolSelected(drawMode: ShapeDrawMode, tool: MapDrawToolMode): boolean {
  return drawMode === mapDrawToolToShapeMode(tool);
}
