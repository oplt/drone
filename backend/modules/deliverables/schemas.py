from __future__ import annotations

from pydantic import BaseModel


class DeliverableCreate(BaseModel):
    type: str  # GEOJSON | KML | HTML_SUMMARY | QA_CHECKLIST
    expires_in_days: int | None = 30
