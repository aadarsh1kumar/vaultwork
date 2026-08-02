import uuid
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base
from app.models.enums import DisputeStatus
from app.models.mixins import TimestampMixin, UUIDPKMixin
from app.models.types import GUID


class Dispute(Base, UUIDPKMixin, TimestampMixin):
    __tablename__ = "disputes"

    project_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("projects.id"), nullable=False
    )
    milestone_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), ForeignKey("milestones.id"), nullable=True
    )
    raised_by_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("users.id"), nullable=False
    )

    reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[DisputeStatus] = mapped_column(
        Enum(DisputeStatus), nullable=False, default=DisputeStatus.OPEN
    )

    # AI-generated neutral summary comparing requirements/work/feedback
    ai_dispute_summary: Mapped[str | None] = mapped_column(Text, nullable=True)

    admin_resolution_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    project = relationship("Project", back_populates="disputes")

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Dispute {self.id} ({self.status})>"
