import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import DisputeStatus


class DisputeCreate(BaseModel):
    project_id: uuid.UUID
    milestone_id: uuid.UUID | None = None
    reason: str = Field(min_length=10)


class DisputeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    milestone_id: uuid.UUID | None
    raised_by_id: uuid.UUID
    reason: str
    status: DisputeStatus
    ai_dispute_summary: str | None
    admin_resolution_notes: str | None
    resolved_at: datetime | None
    created_at: datetime
