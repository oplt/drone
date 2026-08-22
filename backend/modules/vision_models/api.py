from fastapi import APIRouter

from backend.modules.compute.api import tenant_router as compute_tenant_router
from backend.modules.vision_models.dataset_api import router as dataset_router
from backend.modules.vision_models.governance_api import router as governance_router
from backend.modules.vision_models.learning_api import router as learning_router
from backend.modules.vision_models.project_api import router as project_router
from backend.modules.vision_models.training_api import router as training_router
from backend.modules.vision_models.training_events_api import router as training_events_router

router = APIRouter(prefix="/vision", tags=["agricultural-vision"])
router.include_router(project_router)
router.include_router(dataset_router)
router.include_router(training_router)
router.include_router(training_events_router)
router.include_router(learning_router)
router.include_router(governance_router)
router.include_router(compute_tenant_router)
