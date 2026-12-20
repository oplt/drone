from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.infrastructure.runtime.blocking import run_blocking
from backend.modules.vision.models.models import DatasetImage, DatasetVersion, VisionClass
from backend.modules.vision.models.service.dataset_service import build_yolo_dataset
from backend.modules.vision.models.service.storage import VisionStorage

MATERIALIZATION_PAGE_SIZE = 200


async def materialize_yolo_dataset_paged(
    db: AsyncSession,
    *,
    project_id: str,
    dataset: DatasetVersion,
    classes: list[VisionClass],
    output_dir: Path,
    storage: VisionStorage,
    page_size: int = MATERIALIZATION_PAGE_SIZE,
) -> tuple[Path, int, int]:
    """Materialize a locked snapshot without retaining its full ORM graph."""
    last_id: str | None = None
    image_count = 0
    page_count = 0
    config_path: Path | None = None
    while True:
        statement = (
            select(DatasetImage)
            .options(
                selectinload(DatasetImage.annotations),
                selectinload(DatasetImage.storage_object),
            )
            .where(DatasetImage.dataset_id == dataset.id, DatasetImage.selected.is_(True))
            .order_by(DatasetImage.id)
            .limit(max(1, min(page_size, 1000)))
        )
        if last_id is not None:
            statement = statement.where(DatasetImage.id > last_id)
        images = list((await db.scalars(statement)).unique().all())
        if not images:
            break
        config_path = await run_blocking(
            build_yolo_dataset,
            project_id=project_id,
            dataset=dataset,
            images=images,
            classes=classes,
            output_dir=output_dir,
            storage=storage,
            boundary="filesystem",
            operation="materialize_vision_dataset_page",
            timeout_s=300,
        )
        image_count += len(images)
        page_count += 1
        last_id = images[-1].id
    if config_path is None:
        raise ValueError("Dataset contains no selected images")
    return config_path, image_count, page_count


async def materialize_training_dataset(
    db: AsyncSession,
    *,
    project_id: str,
    dataset: DatasetVersion,
    classes: list[VisionClass],
    output_dir: Path,
    storage: VisionStorage,
    builder: Callable[..., Path] = build_yolo_dataset,
) -> tuple[Path, int, int]:
    """Use bounded pages in production and retain the loaded-graph test seam."""
    loaded_images = getattr(dataset, "__dict__", {}).get("images")
    if loaded_images is None:
        return await materialize_yolo_dataset_paged(
            db,
            project_id=project_id,
            dataset=dataset,
            classes=classes,
            output_dir=output_dir,
            storage=storage,
        )
    selected = [image for image in loaded_images if image.selected]
    config = builder(
        project_id=project_id,
        dataset=dataset,
        images=selected,
        classes=classes,
        output_dir=output_dir,
        storage=storage,
    )
    return config, len(selected), 1
