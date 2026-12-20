from __future__ import annotations

from backend.modules.imagery.photogrammetry.ingest import DroneSyncIngestService
from backend.modules.imagery.photogrammetry.storage import StorageService
from backend.modules.imagery.photogrammetry.webodm_client import WebODMClient
from backend.modules.imagery.mapping.job import MappingProcessingJob
from backend.modules.imagery.mapping.service.workflow import PhotogrammetryService
from backend.modules.platform.settings.repository import SettingsRepository
from backend.modules.platform.settings.service import get_runtime_settings


def build_photogrammetry_service() -> PhotogrammetryService:
    return PhotogrammetryService(WebODMClient(), StorageService(), DroneSyncIngestService())


def build_mapping_job() -> MappingProcessingJob:
    async def load_runtime_settings() -> object:
        return await get_runtime_settings(SettingsRepository())

    return MappingProcessingJob(build_photogrammetry_service(), before_run=load_runtime_settings)
