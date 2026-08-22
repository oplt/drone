from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import uuid4

from sqlalchemy import JSON, CheckConstraint, DateTime, ForeignKey, Index, String, func
from sqlalchemy.orm import Mapped, mapped_column

from backend.core.database.base import Base


class OperationalAuditEvent(Base):
    """Canonical, append-only audit event for sensitive platform actions."""

    __tablename__ = "operational_audit_events"
    __table_args__ = (
        CheckConstraint(
            "outcome IN ('success', 'failure', 'denied')",
            name="ck_operational_audit_outcome",
        ),
        Index("ix_operational_audit_org_time", "org_id", "occurred_at"),
        Index("ix_operational_audit_actor_time", "actor_user_id", "occurred_at"),
        Index(
            "ix_operational_audit_resource_time",
            "resource_type",
            "resource_id",
            "occurred_at",
        ),
        Index("ix_operational_audit_action_time", "action", "occurred_at"),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid4())
    )
    org_id: Mapped[int | None] = mapped_column(
        ForeignKey("organizations.id", ondelete="SET NULL"), nullable=True
    )
    actor_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    action: Mapped[str] = mapped_column(String(96), nullable=False)
    resource_type: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    outcome: Mapped[str] = mapped_column(String(16), nullable=False, default="success")
    source: Mapped[str] = mapped_column(String(48), nullable=False, default="platform")
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

