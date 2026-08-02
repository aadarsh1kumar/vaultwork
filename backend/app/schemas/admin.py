import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import ProjectStatus, UserRole


class AdminUserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    full_name: str
    email: str
    role: UserRole
    is_active: bool
    is_verified: bool
    created_at: datetime


class UserActiveStatusUpdate(BaseModel):
    is_active: bool


class AdminProjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    status: ProjectStatus
    total_budget: Decimal
    currency: str
    client_id: uuid.UUID
    freelancer_id: uuid.UUID | None
    created_at: datetime


class DisputeResolutionRequest(BaseModel):
    resolution: Literal["release_to_freelancer", "refund_to_client", "dismissed"] = Field(
        description=(
            "release_to_freelancer: pay the held escrow to the freelancer. "
            "refund_to_client: return the held escrow to the client. "
            "dismissed: close the dispute without moving money "
            "(also the only option for project-level disputes with no milestone)."
        )
    )
    admin_resolution_notes: str = Field(min_length=5)
