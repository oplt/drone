from __future__ import annotations

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.modules.agents.models import AgentRun
from backend.modules.agents.repository import prompt_hash
from backend.modules.agriculture.finding_provenance import assemble_finding_provenance
from backend.modules.agriculture.models import (
    AgricultureFlight,
    AgricultureObservation,
    AgricultureObservationEvidence,
)
from backend.modules.agriculture.p5_models import AgricultureAgronomyRule
from backend.modules.governance.action_models import GovernedAction
from backend.modules.governance.action_service import create_action
from backend.modules.platform.identity.dependencies import OrgUser


class VerifiedAgricultureRecommendationService:
    async def create(
        self,
        db: AsyncSession,
        *,
        org_user: OrgUser,
        finding_ids: list[str],
        recommendation_kind: str,
        rationale: str | None,
    ) -> GovernedAction:
        if len(set(finding_ids)) != len(finding_ids):
            raise HTTPException(status_code=422, detail="Finding IDs must be unique")
        observations = list(
            (
                await db.scalars(
                    select(AgricultureObservation)
                    .join(
                        AgricultureFlight,
                        AgricultureFlight.id == AgricultureObservation.flight_id,
                    )
                    .where(
                        AgricultureObservation.id.in_(finding_ids),
                        AgricultureFlight.org_id == org_user.org_id,
                    )
                )
            ).all()
        )
        if len(observations) != len(finding_ids):
            raise HTTPException(status_code=404, detail="One or more findings were not found")
        if any(row.review_state not in {"confirmed", "relabelled"} for row in observations):
            raise HTTPException(
                status_code=409,
                detail="Only human-verified findings can produce recommendations",
            )
        run_ids = {row.run_id for row in observations}
        field_ids = {row.field_id for row in observations}
        flight_ids = {row.flight_id for row in observations}
        if len(run_ids) != 1 or len(field_ids) != 1 or len(flight_ids) != 1:
            raise HTTPException(status_code=409, detail="Findings must belong to one analysis run")
        issue_types = {row.observation_type for row in observations}
        rules = list(
            (
                await db.scalars(
                    select(AgricultureAgronomyRule)
                    .where(
                        AgricultureAgronomyRule.org_id == org_user.org_id,
                        AgricultureAgronomyRule.status == "approved",
                        AgricultureAgronomyRule.issue_type.in_([*issue_types, "*"]),
                    )
                    .order_by(AgricultureAgronomyRule.created_at.desc())
                )
            ).all()
        )
        applicable: dict[str, AgricultureAgronomyRule] = {}
        for issue_type in issue_types:
            applicable[issue_type] = next(
                (rule for rule in rules if rule.issue_type == issue_type),
                next((rule for rule in rules if rule.issue_type == "*"), None),
            )
        missing = sorted(key for key, value in applicable.items() if value is None)
        if missing:
            raise HTTPException(
                status_code=409,
                detail={"code": "APPROVED_RULE_REQUIRED", "issue_types": missing},
            )
        evidence_rows = list(
            (
                await db.scalars(
                    select(AgricultureObservationEvidence).where(
                        AgricultureObservationEvidence.observation_id.in_(finding_ids)
                    )
                )
            ).all()
        )
        evidence_refs = [
            {
                "evidence_id": row.id,
                "observation_id": row.observation_id,
                "detection_id": row.detection_id,
                "frame_lineage_id": row.frame_lineage_id,
                "media_id": row.media_id,
                "source_video_id": row.source_video_id,
                "frame_index": row.frame_index,
                "timestamp_seconds": row.timestamp_seconds,
            }
            for row in evidence_rows
        ]
        if not evidence_refs:
            raise HTTPException(status_code=409, detail="Canonical finding evidence is required")
        observation_refs = [
            {
                "finding_id": row.id,
                "review_state": row.review_state,
                "issue_type": row.observation_type,
                "severity": row.severity,
                "confidence": row.confidence,
                "geometry": row.geometry_geojson,
                "model_version": row.model_version,
                "uncertainty": row.uncertainty,
                "finding_provenance": assemble_finding_provenance(
                    observation=row,
                    canonical_rows=[
                        evidence
                        for evidence in evidence_rows
                        if evidence.observation_id == row.id
                    ],
                ),
            }
            for row in observations
        ]
        rule_refs = [
            {
                "id": rule.id,
                "rule_key": rule.rule_key,
                "version": rule.version,
                "issue_type": rule.issue_type,
                "action_kind": rule.action_kind,
                "parameters": rule.parameters,
                "jurisdiction": rule.jurisdiction,
                "regulatory_reference": rule.regulatory_reference,
            }
            for rule in {value.id: value for value in applicable.values()}.values()
        ]
        max_severity = max(float(row.severity) for row in observations)
        risk_level = "high" if max_severity >= 0.75 else "medium"
        recommendation = {
            "kind": recommendation_kind,
            "summary": (
                f"Review {len(observations)} verified {', '.join(sorted(issue_types))} "
                f"finding(s) and prepare a governed {recommendation_kind.replace('_', ' ')}."
            ),
            "rationale": rationale or "Generated from confirmed CV findings and approved rules.",
            "proposed_actions": [
                {
                    "finding_id": row.id,
                    "action_kind": applicable[row.observation_type].action_kind,
                    "rule_id": applicable[row.observation_type].id,
                    "geometry": row.geometry_geojson,
                }
                for row in observations
            ],
            "human_approval_required": True,
        }
        model_versions = sorted({row.model_version or "unknown" for row in observations})
        input_snapshot = {
            "verified_findings": observation_refs,
            "evidence": evidence_refs,
            "approved_rules": rule_refs,
            "recommendation_kind": recommendation_kind,
        }
        prompt = (
            "Produce only a reviewable agriculture proposal from verified findings, canonical "
            "evidence, and approved operational rules. Never execute treatment or a physical "
            "command."
        )
        agent_run = AgentRun(
            org_id=org_user.org_id,
            user_id=org_user.user.id,
            agent_id="field_survey",
            phase="review",
            llm_task="verified_agriculture_recommendation",
            profile_id="verified-rule-agent-v1",
            model="deterministic-approved-rules",
            prompt_version="verified_agriculture_v1",
            prompt_hash=prompt_hash(prompt),
            prompt_snapshot=prompt,
            input_snapshot=input_snapshot,
            response_preview=recommendation["summary"][:500],
            structured_result=recommendation,
            status="ok",
        )
        db.add(agent_run)
        await db.flush()
        uncertainty = {
            "findings": {row.id: row.uncertainty for row in observations},
            "minimum_confidence": min(float(row.confidence) for row in observations),
        }
        return await create_action(
            db,
            org_id=org_user.org_id,
            owner_user_id=org_user.user.id,
            domain="agriculture",
            subject_type="analysis_run",
            subject_id=next(iter(run_ids)),
            action_kind=f"agriculture.{recommendation_kind}",
            recommendation=recommendation,
            observation_refs=observation_refs,
            evidence_refs=evidence_refs,
            model_version=",".join(model_versions),
            uncertainty=uncertainty,
            operational_rule={"rules": rule_refs},
            risk_level=risk_level,
            requires_approval=True,
            created_by_user_id=org_user.user.id,
            created_by_agent_run_id=agent_run.id,
        )


verified_agriculture_recommendations = VerifiedAgricultureRecommendationService()
