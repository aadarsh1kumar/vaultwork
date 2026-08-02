import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, Enum, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base
from app.models.enums import AIRecommendation, MilestoneStatus
from app.models.mixins import TimestampMixin, UUIDPKMixin
from app.models.types import GUID


class Milestone(Base, UUIDPKMixin, TimestampMixin):
    __tablename__ = "milestones"

    project_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("projects.id"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    order_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    payment_percentage: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    due_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    status: Mapped[MilestoneStatus] = mapped_column(
        Enum(MilestoneStatus), nullable=False, default=MilestoneStatus.PENDING
    )

    # Freelancer submission
    submission_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    repo_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)

    # AI verification output
    ai_progress_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    ai_recommendation: Mapped[AIRecommendation | None] = mapped_column(
        Enum(AIRecommendation), nullable=True
    )
    ai_analysis_summary: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Client decision
    client_decision_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    project = relationship("Project", back_populates="milestones")
    escrow = relationship(
        "Escrow", back_populates="milestone", uselist=False, cascade="all, delete-orphan"
    )
    files = relationship("FileAsset", back_populates="milestone")
    payments = relationship("Payment", back_populates="milestone")

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Milestone {self.title} ({self.status})>"
