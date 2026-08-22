from backend.modules.vision_models.annotation_operations import AnnotationOperations
from backend.modules.vision_models.application_base import (
    VisionAnnotationConflict,
    VisionApplicationBase,
    VisionConflict,
    VisionNotFound,
    VisionValidationError,
    VisionWorkerUnavailable,
)
from backend.modules.vision_models.dataset_ingestion_operations import (
    DatasetIngestionOperations,
)
from backend.modules.vision_models.governance_operations import GovernanceOperations
from backend.modules.vision_models.learning_operations import LearningOperations
from backend.modules.vision_models.prelabel_operations import PrelabelOperations
from backend.modules.vision_models.project_operations import ProjectOperations
from backend.modules.vision_models.training_metric_operations import TrainingMetricOperations
from backend.modules.vision_models.training_operations import TrainingOperations


class VisionApplication(
    ProjectOperations,
    DatasetIngestionOperations,
    AnnotationOperations,
    PrelabelOperations,
    LearningOperations,
    GovernanceOperations,
    TrainingMetricOperations,
    TrainingOperations,
    VisionApplicationBase,
):
    """Tenant-scoped facade over the vision-model workflow operations."""


__all__ = [
    "VisionAnnotationConflict",
    "VisionApplication",
    "VisionConflict",
    "VisionNotFound",
    "VisionValidationError",
    "VisionWorkerUnavailable",
]
