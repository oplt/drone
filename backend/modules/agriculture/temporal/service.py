"""Temporal alignment and observation workflows."""

from __future__ import annotations

from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.modules.agriculture.models import (
    AgricultureAnalysisLayer,
    AgricultureAnalysisRun,
    AgricultureFlight,
    AgricultureObservation,
)
from backend.modules.agriculture.repository import agriculture_repository
from backend.modules.agriculture.temporal.analysis import (
    alignment_metrics,
    build_changes,
    summarize_changes,
)
from backend.modules.agriculture.temporal.comparability import score_comparability
from backend.modules.agriculture.temporal.models import (
    AgricultureFlightAlignment,
    AgricultureObservationChange,
)


class AgricultureTemporalService:
    async def select_reference_flight(
        self,
        db: AsyncSession,
        *,
        current: AgricultureFlight,
        override_flight_id: str | None = None,
        min_quality_score: float = 0.6,
    ) -> AgricultureFlight | None:
        if override_flight_id:
            candidate = await agriculture_repository.get_flight(db, flight_id=override_flight_id)
            if candidate and candidate.field_id == current.field_id and candidate.id != current.id:
                return candidate
            return None
        flights = await agriculture_repository.list_flights(
            db,
            field_id=current.field_id,
            user=type("User", (), {"org_id": current.org_id})(),
            limit=100,
        )
        eligible = []
        for flight in flights:
            if (
                flight.id == current.id
                or flight.created_at >= current.created_at
                or flight.status not in {"review", "published", "archived", "captured"}
            ):
                continue
            quality = flight.quality_summary or {}
            if (
                quality.get("status") not in {"pass", "warning"}
                or float(quality.get("score", 0.0)) < min_quality_score
            ):
                continue
            current_profile = current.profile_snapshot or {}
            candidate_profile = flight.profile_snapshot or {}
            if current_profile.get("crop_type") and candidate_profile.get(
                "crop_type"
            ) != current_profile.get("crop_type"):
                continue
            if current_profile.get("growth_stage") and candidate_profile.get(
                "growth_stage"
            ) != current_profile.get("growth_stage"):
                continue
            if current_profile.get("sensor_inventory") and candidate_profile.get(
                "sensor_inventory"
            ) != current_profile.get("sensor_inventory"):
                continue
            eligible.append(flight)
        return max(eligible, key=lambda item: item.created_at, default=None)

    async def list_comparable_flights(
        self,
        db: AsyncSession,
        *,
        current: AgricultureFlight,
        min_quality_score: float = 0.6,
        limit: int = 25,
    ) -> list[dict[str, Any]]:
        flights = await agriculture_repository.list_flights(
            db,
            field_id=current.field_id,
            user=type("User", (), {"org_id": current.org_id})(),
            limit=100,
        )
        current_run = await self._latest_run(db, current.id)
        current_layer = None
        if current_run is not None:
            current_layer = await db.scalar(
                select(AgricultureAnalysisLayer).where(
                    AgricultureAnalysisLayer.run_id == current_run.id,
                    AgricultureAnalysisLayer.layer_name == "quality",
                )
            )
        candidates: list[dict[str, Any]] = []
        for flight in flights:
            if flight.id == current.id:
                continue
            reference_run = await self._latest_run(db, flight.id)
            reference_layer = None
            if reference_run is not None:
                reference_layer = await db.scalar(
                    select(AgricultureAnalysisLayer).where(
                        AgricultureAnalysisLayer.run_id == reference_run.id,
                        AgricultureAnalysisLayer.layer_name == "quality",
                    )
                )
            alignment = alignment_metrics(current_layer, reference_layer)
            comparability = score_comparability(
                current=current,
                reference=flight,
                current_run=current_run,
                reference_run=reference_run,
                alignment=alignment,
                min_quality_score=min_quality_score,
            )
            candidates.append(
                {
                    "flight_id": flight.id,
                    "created_at": flight.created_at.isoformat() if flight.created_at else None,
                    "status": flight.status,
                    "comparability": comparability,
                    "alignment": alignment,
                }
            )
        candidates.sort(
            key=lambda item: (
                0 if item["comparability"]["eligible"] else 1,
                -float(item["comparability"]["score"]),
                str(item["flight_id"]),
            )
        )
        return candidates[: max(1, limit)]

    async def compare(
        self,
        db: AsyncSession,
        *,
        current: AgricultureFlight,
        reference_flight_id: str | None = None,
        min_quality_score: float = 0.6,
    ) -> dict[str, Any]:
        reference = await self.select_reference_flight(
            db,
            current=current,
            override_flight_id=reference_flight_id,
            min_quality_score=min_quality_score,
        )
        if reference is None:
            raise ValueError("No comparable quality-approved reference flight found")
        current_run = await self._latest_run(db, current.id)
        reference_run = await self._latest_run(db, reference.id)
        if current_run is None or reference_run is None:
            raise ValueError("Both flights require completed agriculture analysis runs")
        current_layer = await db.scalar(
            select(AgricultureAnalysisLayer).where(
                AgricultureAnalysisLayer.run_id == current_run.id,
                AgricultureAnalysisLayer.layer_name == "quality",
            )
        )
        reference_layer = await db.scalar(
            select(AgricultureAnalysisLayer).where(
                AgricultureAnalysisLayer.run_id == reference_run.id,
                AgricultureAnalysisLayer.layer_name == "quality",
            )
        )
        alignment = alignment_metrics(current_layer, reference_layer)
        alignment["metrics"] = {
            **dict(alignment.get("metrics") or {}),
            "current_run_id": current_run.id,
            "reference_run_id": reference_run.id,
            "methodology_version": "observation_change.v1",
            "matching_policy": "same_type_geometric_overlap",
            "alignment_status": alignment.get("status"),
        }
        comparability = score_comparability(
            current=current,
            reference=reference,
            current_run=current_run,
            reference_run=reference_run,
            alignment=alignment,
            min_quality_score=min_quality_score,
        )
        comparison_status = (
            "failed"
            if alignment.get("status") == "failed"
            else "incompatible"
            if not comparability.get("eligible")
            else "completed"
        )
        alignment["metrics"]["comparison_status"] = comparison_status
        alignment_row = await db.scalar(
            select(AgricultureFlightAlignment).where(
                AgricultureFlightAlignment.current_flight_id == current.id,
                AgricultureFlightAlignment.reference_flight_id == reference.id,
            )
        )
        if alignment_row is None:
            alignment_row = AgricultureFlightAlignment(
                field_id=current.field_id,
                current_flight_id=current.id,
                reference_flight_id=reference.id,
            )
            db.add(alignment_row)
        for key, value in alignment.items():
            setattr(alignment_row, key, value)
        alignment_row.comparability = comparability
        if alignment.get("status") == "failed" or not comparability.get("eligible"):
            # Never silently emit deltas for incompatible model/sensor/calibration inputs.
            await db.execute(
                delete(AgricultureObservationChange).where(
                    AgricultureObservationChange.current_flight_id == current.id,
                    AgricultureObservationChange.reference_flight_id == reference.id,
                )
            )
            await db.commit()
            return {
                "status": comparison_status,
                "current_flight_id": current.id,
                "reference_flight_id": reference.id,
                "alignment": alignment,
                "comparability": comparability,
                "changes": [],
                "summary": {},
                "source_runs": {"current": current_run.id, "reference": reference_run.id},
                "methodology": {
                    "version": "observation_change.v1",
                    "alignment": alignment.get("method"),
                    "matching": "same_type_geometric_overlap",
                },
            }
        current_rows = list(
            (
                await db.scalars(
                    select(AgricultureObservation).where(
                        AgricultureObservation.run_id == current_run.id
                    )
                )
            ).all()
        )
        previous_rows = list(
            (
                await db.scalars(
                    select(AgricultureObservation).where(
                        AgricultureObservation.run_id == reference_run.id
                    )
                )
            ).all()
        )
        payloads = build_changes(
            current_rows,
            previous_rows,
            current_flight_id=current.id,
            reference_flight_id=reference.id,
            field_id=current.field_id,
        )
        for payload in payloads:
            uncertainty = dict(payload.get("uncertainty") or {})
            uncertainty["comparability_warnings"] = list(comparability.get("warnings") or [])
            uncertainty["comparability_score"] = comparability.get("score")
            payload["uncertainty"] = uncertainty
        await db.execute(
            delete(AgricultureObservationChange).where(
                AgricultureObservationChange.current_flight_id == current.id,
                AgricultureObservationChange.reference_flight_id == reference.id,
            )
        )
        db.add_all(AgricultureObservationChange(**payload) for payload in payloads)
        await db.commit()
        return {
            "status": comparison_status,
            "current_flight_id": current.id,
            "reference_flight_id": reference.id,
            "alignment": alignment,
            "comparability": comparability,
            "changes": payloads,
            "summary": summarize_changes(payloads),
            "source_runs": {"current": current_run.id, "reference": reference_run.id},
            "methodology": {
                "version": "observation_change.v1",
                "alignment": alignment.get("method"),
                "matching": "same_type_geometric_overlap",
            },
        }

    async def _latest_run(self, db: AsyncSession, flight_id: str) -> AgricultureAnalysisRun | None:
        return await db.scalar(
            select(AgricultureAnalysisRun)
            .where(
                AgricultureAnalysisRun.flight_id == flight_id,
                AgricultureAnalysisRun.status.in_(["review", "completed", "published"]),
            )
            .order_by(AgricultureAnalysisRun.created_at.desc())
            .limit(1)
        )


agriculture_temporal_service = AgricultureTemporalService()
