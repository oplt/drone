"""YOLO dataset export and annotation import."""

from __future__ import annotations

import zipfile
from pathlib import Path
from uuid import uuid4

from backend.modules.vision.models.models import DatasetImage, DatasetVersion, VisionClass
from backend.modules.vision.models.service.dataset_service import (
    DatasetServiceError,
    build_yolo_dataset,
)
from backend.modules.vision.models.service.storage import VisionStorage


def build_yolo_export(
    *,
    project_id: str,
    dataset: DatasetVersion,
    images: list[DatasetImage],
    classes: list[VisionClass],
    storage: VisionStorage,
) -> Path:
    export_root = storage.project_path(
        project_id, "datasets", f"v{dataset.version}", "exports", str(uuid4())
    )
    build_yolo_dataset(
        project_id=project_id,
        dataset=dataset,
        images=images,
        classes=classes,
        output_dir=export_root,
        storage=storage,
    )
    archive_path = export_root.with_suffix(".zip")
    with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in export_root.rglob("*"):
            if path.is_file():
                archive.write(path, path.relative_to(export_root))
    return archive_path


def parse_yolo_annotation_zip(
    content: bytes,
    *,
    image_ids: set[str],
    class_ids: list[str],
) -> dict[str, list[tuple[str, float, float, float, float]]]:
    from io import BytesIO

    parsed: dict[str, list[tuple[str, float, float, float, float]]] = {}
    try:
        archive = zipfile.ZipFile(BytesIO(content))
    except zipfile.BadZipFile as exc:
        raise DatasetServiceError("Annotation import must be a ZIP archive") from exc
    with archive:
        if len(archive.infolist()) > 20_000:
            raise DatasetServiceError("Annotation archive contains too many files")
        for info in archive.infolist():
            path = Path(info.filename)
            if path.is_absolute() or ".." in path.parts or path.suffix.lower() != ".txt":
                continue
            image_id = path.stem
            if image_id not in image_ids:
                continue
            rows: list[tuple[str, float, float, float, float]] = []
            text_content = archive.read(info).decode("utf-8")
            for line_number, line in enumerate(text_content.splitlines(), start=1):
                if not line.strip():
                    continue
                parts = line.split()
                if len(parts) != 5:
                    raise DatasetServiceError(
                        f"{info.filename}:{line_number}: expected five YOLO values"
                    )
                class_index_value = int(parts[0])
                if class_index_value < 0 or class_index_value >= len(class_ids):
                    raise DatasetServiceError(
                        f"{info.filename}:{line_number}: class index is out of range"
                    )
                center_x, center_y, width, height = map(float, parts[1:])
                x1, y1 = center_x - width / 2, center_y - height / 2
                x2, y2 = center_x + width / 2, center_y + height / 2
                if not (0 <= x1 < x2 <= 1 and 0 <= y1 < y2 <= 1):
                    raise DatasetServiceError(
                        f"{info.filename}:{line_number}: box is outside normalized bounds"
                    )
                rows.append((class_ids[class_index_value], x1, y1, x2, y2))
            parsed[image_id] = rows
    return parsed
