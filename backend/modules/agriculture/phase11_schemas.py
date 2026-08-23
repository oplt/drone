"""HTTP contracts for Phase 11 agriculture differentiation."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class SolutionPackAssignIn(BaseModel):
    pack_id: str | None = Field(default=None, max_length=64)


class SyncOpIn(BaseModel):
    id: str = Field(min_length=1, max_length=80)
    kind: Literal["observation_review", "zone_approval", "zone_update"]
    target_id: str = Field(min_length=1, max_length=80)
    expected_review_state: str | None = Field(default=None, max_length=32)
    expected_revision: int | None = Field(default=None, ge=1)
    payload: dict[str, Any] = Field(default_factory=dict)


class SyncIn(BaseModel):
    ops: list[SyncOpIn] = Field(default_factory=list, max_length=100)


class SyncConflictOut(BaseModel):
    op_id: str
    kind: str
    target_id: str
    reason: str
    server_state: dict[str, Any] = Field(default_factory=dict)
    client_expected: dict[str, Any] = Field(default_factory=dict)


class SyncOut(BaseModel):
    applied: list[str] = Field(default_factory=list)
    conflicts: list[SyncConflictOut] = Field(default_factory=list)
    ignored: list[str] = Field(default_factory=list)


class ClosedLoopExecuteOut(BaseModel):
    id: str
    state: str
    execution_result: dict[str, Any] = Field(default_factory=dict)
    physical_actuation: bool = False
