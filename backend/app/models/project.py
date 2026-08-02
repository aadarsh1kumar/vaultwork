import uuid
from decimal import Decimal

from sqlalchemy import Enum, ForeignKey, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base
from app.models.enums import ProjectStatus
from app.models.mixins import TimestampMixin, UUIDPKMixin
from app.models.types import GUID


class Project(Base, UUIDPKMixin, TimestampMixin):
    __tablename__ = "projects"

    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[ProjectStatus] = mapped_column(
        Enum(ProjectStatus), nullable=False, default=ProjectStatus.DRAFT
    )
    total_budget: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=0)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="INR")

    client_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("users.id"), nullable=False)
    freelancer_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), ForeignKey("users.id"), nullable=True
    )

    # AI-generated planning metadata
    ai_estimated_duration_days: Mapped[int | None] = mapped_column(nullable=True)
    ai_planner_raw_response: Mapped[str | None] = mapped_column(Text, nullable=True)

    client = relationship("User", back_populates="client_projects", foreign_keys=[client_id])
    freelancer = relationship(
        "User", back_populates="freelancer_projects", foreign_keys=[freelancer_id]
    )
    milestones = relationship(
        "Milestone", back_populates="project", cascade="all, delete-orphan",
        order_by="Milestone.order_index",
    )
    disputes = relationship("Dispute", back_populates="project")

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Project {self.title} ({self.status})>"
