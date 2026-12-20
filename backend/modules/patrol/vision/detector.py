from __future__ import annotations

import logging

from backend.modules.patrol.vision.models import Detection, FramePacket
from backend.modules.vision.inference.model_storage import ensure_model_file
from backend.modules.vision.inference.schemas import BUILTIN_MODEL_NAMES, CUSTOM_MODEL_PREFIX
from backend.modules.vision.inference.service.detector import _device_name, load_yolo_model
from backend.modules.vision.inference.model_storage import resolve_model_artifact

log = logging.getLogger(__name__)
DEFAULT_ALLOWED_LABELS = frozenset(
    {"person", "car", "truck", "bus", "motorcycle", "bicycle", "dog", "cat"}
)

try:
    import torch
    from ultralytics import YOLO
except Exception:  # pragma: no cover - optional dependency
    torch = None
    YOLO = None


class ObjectDetector:
    def __init__(
        self,
        model_path: str,
        conf: float = 0.35,
        iou: float = 0.45,
        allowed_labels: set[str] | frozenset[str] | None = None,
        class_confidence: dict[str, float] | None = None,
    ):
        self.model_path = model_path
        self.conf = float(conf)
        self.iou = float(iou)
        self.allowed = frozenset(allowed_labels or DEFAULT_ALLOWED_LABELS)
        self.class_confidence = {
            str(label).strip().lower(): max(0.0, min(1.0, float(value)))
            for label, value in (class_confidence or {}).items()
        }
        self._model = None

    def set_allowed_labels(self, allowed_labels: set[str] | frozenset[str] | None) -> None:
        if allowed_labels is None:
            self.allowed = DEFAULT_ALLOWED_LABELS
            return
        normalized = frozenset(
            str(label).strip().lower() for label in allowed_labels if str(label).strip()
        )
        self.allowed = normalized if normalized else frozenset()

    def _ensure_model(self):
        if self._model is not None:
            return self._model
        if YOLO is None:
            raise RuntimeError(
                "ultralytics is not installed. Install 'ultralytics' and a compatible "
                "torch build to enable ML detection."
            )
        local_path = (
            str(ensure_model_file(self.model_path))
            if self.model_path in BUILTIN_MODEL_NAMES
            or self.model_path.startswith(CUSTOM_MODEL_PREFIX)
            else self.model_path
        )
        artifact = resolve_model_artifact(self.model_path, model_path=local_path)
        device = _device_name()
        self._device = device
        self._model = load_yolo_model(
            str(local_path),
            artifact_hash=artifact.artifact_hash,
            device=device,
        )
        return self._model

    def detect(self, packet: FramePacket) -> list[Detection]:
        if not self.allowed:
            return []

        model = self._ensure_model()
        detections: list[Detection] = []

        if torch is None:
            raise RuntimeError("torch is not installed; detector cannot run")

        with torch.inference_mode():
            results = model.predict(
                source=packet.image,
                conf=self.conf,
                iou=self.iou,
                device=getattr(self, "_device", _device_name()),
                verbose=False,
            )

        for result in results:
            names = result.names
            boxes = result.boxes
            if boxes is None:
                continue
            for box in boxes:
                cls_id = int(box.cls[0].item())
                label = str(names[cls_id])
                if label not in self.allowed:
                    continue
                conf = float(box.conf[0].item())
                if conf < self.class_confidence.get(label.lower(), self.conf):
                    continue
                x1, y1, x2, y2 = map(int, box.xyxy[0].tolist())
                detections.append(Detection(label=label, confidence=conf, bbox=(x1, y1, x2, y2)))

        return detections
