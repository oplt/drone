import type { VisionClass } from "../workflows/vision/visionTypes";
import type { ImageBox } from "../workflows/vision/visionGeometry";

export type AnnotationDraft = ImageBox & {
  id: string;
  class_id: string;
  source?: "manual" | "auto" | "imported";
  confidence?: number | null;
  proposal_state?: "proposed" | "accepted" | "edited" | null;
  proposal_model_version_id?: string | null;
  proposal_model_checksum?: string | null;
  proposal_generated_at?: string | null;
};

export type AnnotationTool = "select" | "draw" | "pan";

export type AnnotationCanvasHandle = {
  fit: () => void;
  zoomIn: () => void;
  zoomOut: () => void;
  cancel: () => void;
};

export type AnnotationCanvasProps = {
  imageUrl: string;
  imageWidth: number;
  imageHeight: number;
  classes: VisionClass[];
  annotations: AnnotationDraft[];
  activeClassId: string | null;
  selectedId: string | null;
  tool: AnnotationTool;
  onSelect: (id: string | null) => void;
  onChange: (annotations: AnnotationDraft[]) => void;
  onZoomChange?: (zoom: number) => void;
};
