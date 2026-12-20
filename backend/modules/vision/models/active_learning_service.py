from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.modules.agriculture.models import (
    AgricultureFlight,
    AgricultureObservation,
    AgricultureObservationEvidence,
)
from backend.modules.platform.identity.models import User
from backend.modules.vision.models.learning_models import ActiveLearningCandidate
from backend.modules.vision.models.training_models import ModelVersion

ACTIVE_LEARNING_MIN_SCORE = 0.15


@dataclass(frozen=True)
class CandidateScore:
    score: float
    reasons: list[dict[str, Any]]
    signals: dict[str, Any]


def _finite_unit(value: Any, default: float = 0.0) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default
    if not math.isfinite(number):
        return default
    return min(1.0, max(0.0, number))


def score_candidate_signals(
    *,
    confidence: float,
    review_state: str,
    class_frequency: float,
    severity: float,
    uncertainty: dict[str, Any] | None,
    provenance: dict[str, Any] | None,
) -> CandidateScore:
    """Return a bounded, explainable hard-example score."""
    uncertainty = uncertainty or {}
    provenance = provenance or {}
    low_confidence = 1.0 - _finite_unit(confidence)
    rare_class = 1.0 - _finite_unit(class_frequency, default=1.0)
    entropy = _finite_unit(
        uncertainty.get("entropy", uncertainty.get("score", uncertainty.get("uncertainty")))
    )
    disagreement = _finite_unit(
        uncertainty.get(
            "model_disagreement",
            provenance.get("model_disagreement", provenance.get("ensemble_disagreement")),
        )
    )
    novelty = _finite_unit(
        uncertainty.get(
            "embedding_distance",
            uncertainty.get("novelty", provenance.get("novelty_score")),
        )
    )
    production_importance = max(
        _finite_unit(severity), _finite_unit(provenance.get("production_importance"))
    )
    rejected = 1.0 if review_state == "rejected" else 0.0
    relabelled = 1.0 if review_state == "relabelled" else 0.0
    weighted = (
        ("low_confidence", low_confidence, 0.30, "Model confidence is low."),
        ("reviewer_rejection", rejected, 0.35, "A reviewer rejected this prediction."),
        ("relabel_correction", relabelled, 0.30, "A reviewer corrected the predicted class."),
        ("rare_class", rare_class, 0.12, "This class is under-represented in production."),
        ("model_disagreement", disagreement, 0.18, "Model or ensemble outputs disagree."),
        ("high_uncertainty", entropy, 0.18, "The uncertainty signal is high."),
        ("visual_novelty", novelty, 0.12, "The visual embedding is distant from known examples."),
        (
            "production_importance",
            production_importance,
            0.10,
            "The finding is frequent or operationally important.",
        ),
    )
    reasons = [
        {
            "code": code,
            "contribution": round(value * weight, 6),
            "value": round(value, 6),
            "explanation": explanation,
        }
        for code, value, weight, explanation in weighted
        if value * weight >= 0.01
    ]
    signals = {
        "confidence": _finite_unit(confidence),
        "review_state": review_state,
        "class_frequency": _finite_unit(class_frequency),
        "severity": _finite_unit(severity),
        "uncertainty": uncertainty,
        "provenance": provenance,
    }
    return CandidateScore(
        score=round(
            min(
                1.0,
                sum(value * weight for _, value, weight, _ in weighted if value * weight >= 0.01),
            ),
            6,
        ),
        reasons=reasons,
        signals=signals,
    )


def _scope_key(user: User) -> str:
    return f"org:{user.org_id}" if user.org_id is not None else f"user:{user.id}"


def _evidence_fingerprint(
    observation: AgricultureObservation, evidence: AgricultureObservationEvidence | None
) -> str:
    if evidence and evidence.source_video_id:
        temporal_bucket = (
            int(evidence.timestamp_seconds)
            if evidence.timestamp_seconds is not None
            else int((evidence.frame_index or 0) / 5)
        )
        identity = {
            "source_video_id": evidence.source_video_id,
            "temporal_bucket": temporal_bucket,
        }
    else:
        identity = {
            "frame_lineage_id": evidence.frame_lineage_id if evidence else None,
            "evidence_path": evidence.evidence_path if evidence else None,
            "fallback_observation_id": None if evidence else observation.id,
        }
    return hashlib.sha256(
        json.dumps(identity, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


async def _visible_observation(
    db: AsyncSession, observation_id: str, user: User
) -> tuple[AgricultureObservation, AgricultureFlight] | None:
    row = (
        await db.execute(
            select(AgricultureObservation, AgricultureFlight)
            .join(AgricultureFlight, AgricultureFlight.id == AgricultureObservation.flight_id)
            .where(AgricultureObservation.id == observation_id)
        )
    ).one_or_none()
    if row is None:
        return None
    observation, flight = row
    if user.org_id is not None:
        return (observation, flight) if flight.org_id == user.org_id else None
    return (observation, flight) if flight.org_id is None else None


async def score_active_learning_observation(
    db: AsyncSession,
    *,
    observation_id: str,
    user: User,
    class_frequency: float | None = None,
) -> tuple[ActiveLearningCandidate, bool] | None:
    visible = await _visible_observation(db, observation_id, user)
    if visible is None:
        return None
    observation, flight = visible
    evidence = await db.scalar(
        select(AgricultureObservationEvidence)
        .where(AgricultureObservationEvidence.observation_id == observation.id)
        .order_by(
            AgricultureObservationEvidence.detection_id.is_(None),
            AgricultureObservationEvidence.created_at,
        )
        .limit(1)
    )
    if class_frequency is None:
        type_count = int(
            await db.scalar(
                select(func.count())
                .select_from(AgricultureObservation)
                .where(
                    AgricultureObservation.run_id == observation.run_id,
                    AgricultureObservation.observation_type == observation.observation_type,
                )
            )
            or 0
        )
        total_count = int(
            await db.scalar(
                select(func.count())
                .select_from(AgricultureObservation)
                .where(AgricultureObservation.run_id == observation.run_id)
            )
            or 1
        )
        class_frequency = type_count / max(1, total_count)
    provenance = dict(observation.provenance or {})
    inference_jobs = [
        item for item in provenance.get("inference_jobs", []) if isinstance(item, dict)
    ]
    vision_version_ids = sorted(
        {
            str(item["vision_model_version_id"])
            for item in inference_jobs
            if item.get("vision_model_version_id")
        }
    )
    if len(vision_version_ids) > 1:
        provenance["model_disagreement"] = 1.0
    result = score_candidate_signals(
        confidence=observation.confidence,
        review_state=observation.review_state,
        class_frequency=class_frequency,
        severity=observation.severity,
        uncertainty=observation.uncertainty,
        provenance=provenance,
    )
    if result.score < ACTIVE_LEARNING_MIN_SCORE:
        return None
    model_version = (
        vision_version_ids[0] if vision_version_ids else str(observation.model_version or "unknown")
    )
    linked_version = await db.get(ModelVersion, model_version)
    fingerprint = _evidence_fingerprint(observation, evidence)
    scope_key = _scope_key(user)
    existing = await db.scalar(
        select(ActiveLearningCandidate).where(
            ActiveLearningCandidate.scope_key == scope_key,
            ActiveLearningCandidate.dedupe_fingerprint == fingerprint,
            ActiveLearningCandidate.model_version == model_version,
        )
    )
    evidence_snapshot = {
        "detection_id": evidence.detection_id if evidence else None,
        "source_video_id": evidence.source_video_id if evidence else None,
        "frame_index": evidence.frame_index if evidence else None,
        "timestamp_seconds": evidence.timestamp_seconds if evidence else None,
        "preview_url": (
            f"/video-analysis/evidence/{evidence.detection_id}/content"
            if evidence and evidence.detection_id
            else None
        ),
    }
    if existing is not None:
        if existing.source_observation_id == observation.id:
            existing.score = result.score
            existing.reasons = result.reasons
            existing.reason_codes = (
                "|" + "|".join(reason["code"] for reason in result.reasons) + "|"
            )
            existing.signal_snapshot = result.signals
            existing.evidence_snapshot = evidence_snapshot
        else:
            existing.duplicate_count += 1
            snapshot = dict(existing.signal_snapshot or {})
            duplicate_ids = list(snapshot.get("duplicate_source_observation_ids") or [])
            if observation.id not in duplicate_ids:
                duplicate_ids.append(observation.id)
            snapshot["duplicate_source_observation_ids"] = duplicate_ids[:100]
            existing.signal_snapshot = snapshot
        return existing, False
    candidate = ActiveLearningCandidate(
        scope_key=scope_key,
        org_id=flight.org_id,
        source_observation_id=observation.id,
        source_evidence_id=evidence.id if evidence else None,
        source_run_id=observation.run_id,
        vision_model_version_id=linked_version.id if linked_version else None,
        model_version=model_version,
        observation_class=observation.review_label or observation.observation_type,
        field_id=observation.field_id,
        score=result.score,
        reasons=result.reasons,
        reason_codes="|" + "|".join(reason["code"] for reason in result.reasons) + "|",
        signal_snapshot=result.signals,
        evidence_snapshot=evidence_snapshot,
        dedupe_fingerprint=fingerprint,
    )
    db.add(candidate)
    return candidate, True


async def score_active_learning_run(
    db: AsyncSession, *, run_id: str, user: User
) -> tuple[int, int, int]:
    flight = await db.scalar(
        select(AgricultureFlight)
        .join(AgricultureAnalysisRun, AgricultureAnalysisRun.flight_id == AgricultureFlight.id)
        .where(AgricultureAnalysisRun.id == run_id)
    )
    if flight is None or flight.org_id != user.org_id:
        return 0, 0, 0
    class_counts = dict(
        (
            await db.execute(
                select(
                    AgricultureObservation.observation_type,
                    func.count(AgricultureObservation.id),
                )
                .where(AgricultureObservation.run_id == run_id)
                .group_by(AgricultureObservation.observation_type)
            )
        ).all()
    )
    total = max(1, sum(int(value) for value in class_counts.values()))
    created = 0
    updated = 0
    scored = 0
    last_id: str | None = None
    while True:
        statement = (
            select(AgricultureObservation)
            .where(AgricultureObservation.run_id == run_id)
            .order_by(AgricultureObservation.id)
            .limit(500)
        )
        if last_id is not None:
            statement = statement.where(AgricultureObservation.id > last_id)
        observations = list((await db.scalars(statement)).all())
        if not observations:
            break
        for observation in observations:
            outcome = await score_active_learning_observation(
                db,
                observation_id=observation.id,
                user=user,
                class_frequency=(int(class_counts.get(observation.observation_type, 0)) / total),
            )
            scored += 1
            if outcome is not None and outcome[1]:
                created += 1
            elif outcome is not None:
                updated += 1
        last_id = observations[-1].id
    await db.commit()
    return scored, created, updated


# Avoid an import cycle in type-checked runtime code.
from backend.modules.agriculture.models import AgricultureAnalysisRun  # noqa: E402
