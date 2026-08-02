import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import ProjectStatus
from app.schemas.milestone import MilestoneOut


class ProjectCreate(BaseModel):
    title: str = Field(min_length=3, max_length=255)
    description: str = Field(min_length=20, description="Detailed project requirements")
    total_budget: Decimal = Field(gt=0)
    currency: str = Field(default="INR", min_length=3, max_length=3)


class ProjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    description: str
    status: ProjectStatus
    total_budget: Decimal
    currency: str
    client_id: uuid.UUID
    freelancer_id: uuid.UUID | None
    ai_estimated_duration_days: int | None
    created_at: datetime
    updated_at: datetime


class ProjectDetailOut(ProjectOut):
    milestones: list[MilestoneOut] = []


class ProjectAssignFreelancer(BaseModel):
    freelancer_id: uuid.UUID


class FreelancerProjectSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    description: str
    status: ProjectStatus
    total_budget: Decimal
    currency: str
    client_id: uuid.UUID
    created_at: datetime
