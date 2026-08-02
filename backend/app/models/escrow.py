import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, Enum, ForeignKey, Numeric
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base
from app.models.enums import EscrowStatus
from app.models.mixins import TimestampMixin, UUIDPKMixin
from app.models.types import GUID


class Escrow(Base, UUIDPKMixin, TimestampMixin):
    __tablename__ = "escrows"

    milestone_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("milestones.id"), nullable=False, unique=True
    )
    amount_held: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    status: Mapped[EscrowStatus] = mapped_column(
        Enum(EscrowStatus), nullable=False, default=EscrowStatus.HELD
    )
    funded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    released_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    milestone = relationship("Milestone", back_populates="escrow")

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Escrow {self.amount_held} ({self.status})>"
