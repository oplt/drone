import type { ShapeDrawMode } from "./drawingShapes";

export function routeToolToDrawMode(tool: ShapeDrawMode): ShapeDrawMode {
  return ["rectangle", "circle", "triangle"].includes(tool) ? "polygon" : tool;
}
