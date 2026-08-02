import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class FileAssetOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    milestone_id: uuid.UUID | None
    uploaded_by_id: uuid.UUID
    file_name: str
    file_url: str
    content_type: str | None
    size_bytes: int | None
    created_at: datetime
