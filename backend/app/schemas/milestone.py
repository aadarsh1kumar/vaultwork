import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import AIRecommendation, MilestoneStatus


class MilestoneOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    title: str
    description: str
    order_index: int
    amount: Decimal
    payment_percentage: Decimal
    due_date: datetime | None
    status: MilestoneStatus

    submission_notes: str | None
    submitted_at: datetime | None
    repo_url: str | None

    ai_progress_score: Decimal | None
    ai_recommendation: AIRecommendation | None
    ai_analysis_summary: str | None

    client_decision_notes: str | None
    decided_at: datetime | None

    created_at: datetime
    updated_at: datetime


class MilestoneGenerateRequest(BaseModel):
    """Currently takes no extra input beyond what's already on the project,
    but kept as its own model so we can add hints (e.g. preferred milestone
    count) without breaking the endpoint signature."""

    pass


class MilestoneGenerateResponse(BaseModel):
    milestones: list[MilestoneOut]
    ai_generated: bool
    estimated_duration_days: int


class MilestoneUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=255)
    description: str | None = None
    amount: Decimal | None = Field(default=None, gt=0)
    payment_percentage: Decimal | None = Field(default=None, gt=0, le=100)
    due_date: datetime | None = None
    order_index: int | None = None


class MilestoneDecision(BaseModel):
    decision: Literal["approved", "revision_requested", "rejected"]
    notes: str | None = None


class MilestoneSubmit(BaseModel):
    submission_notes: str = Field(min_length=5)
    repo_url: str | None = None
