import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.enums import NotificationType


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    type: NotificationType
    message: str
    is_read: bool
    link: str | None
    created_at: datetime


class UnreadCountOut(BaseModel):
    unread_count: int
