from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from sqlalchemy import Text, cast, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.modules.agriculture.models import (
    AgricultureAnalysisRun,
    AgricultureFlight,
    AgricultureObservation,
)
from backend.modules.platform.identity.models import User
from backend.modules.vision.models.models import ModelVersion


@dataclass
class DriftCounters:
    total: int
    states: Counter[str]
    confidence: Counter[str]
    classes: Counter[str]
    fields: Counter[str]
    crops: Counter[str]
    environments: Counter[str]


def _confidence_bucket(value: float) -> str:
    if value < 0.2:
        return "0-20%"
    if value < 0.4:
        return "20-40%"
    if value < 0.6:
        return "40-60%"
    if value < 0.8:
        return "60-80%"
    return "80-100%"


async def aggregate_model_drift(
    db: AsyncSession, *, model_version: str, user: User
) -> DriftCounters:
    registered = await db.get(ModelVersion, model_version)
    aliases = {model_version}
    if registered is not None:
        aliases.update({str(registered.version), f"v{registered.version}", registered.checksum})
    counters = DriftCounters(
        total=0,
        states=Counter(),
        confidence=Counter(),
        classes=Counter(),
        fields=Counter(),
        crops=Counter(),
        environments=Counter(),
    )
    last_id: str | None = None
    while True:
        statement = (
            select(AgricultureObservation, AgricultureFlight)
            .join(AgricultureFlight, AgricultureFlight.id == AgricultureObservation.flight_id)
            .join(
                AgricultureAnalysisRun,
                AgricultureAnalysisRun.id == AgricultureObservation.run_id,
            )
            .where(
                AgricultureFlight.org_id == user.org_id,
                or_(
                    AgricultureObservation.model_version.in_(aliases),
                    cast(AgricultureAnalysisRun.model_versions, Text).like(f"%{model_version}%"),
                ),
            )
            .order_by(AgricultureObservation.id)
            .limit(1000)
        )
        if last_id is not None:
            statement = statement.where(AgricultureObservation.id > last_id)
        rows = list((await db.execute(statement)).all())
        if not rows:
            break
        for observation, flight in rows:
            counters.total += 1
            counters.states[observation.review_state] += 1
            counters.confidence[_confidence_bucket(observation.confidence)] += 1
            counters.classes[observation.observation_type] += 1
            counters.fields[str(observation.field_id)] += 1
            profile = flight.profile_snapshot or {}
            if profile.get("crop_type"):
                counters.crops[str(profile["crop_type"])] += 1
            if profile.get("environment"):
                counters.environments[str(profile["environment"])] += 1
        last_id = rows[-1][0].id
    return counters
