import uuid
from decimal import Decimal

from sqlalchemy import Enum, ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base
from app.models.enums import PaymentStatus, PaymentType
from app.models.mixins import TimestampMixin, UUIDPKMixin
from app.models.types import GUID


class Payment(Base, UUIDPKMixin, TimestampMixin):
    __tablename__ = "payments"

    milestone_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), ForeignKey("milestones.id"), nullable=True
    )
    payer_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("users.id"), nullable=False)
    payee_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), ForeignKey("users.id"), nullable=True
    )

    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="INR")
    type: Mapped[PaymentType] = mapped_column(Enum(PaymentType), nullable=False)
    status: Mapped[PaymentStatus] = mapped_column(
        Enum(PaymentStatus), nullable=False, default=PaymentStatus.PENDING
    )

    razorpay_order_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    razorpay_payment_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    razorpay_signature: Mapped[str | None] = mapped_column(String(255), nullable=True)

    milestone = relationship("Milestone", back_populates="payments")

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Payment {self.amount} {self.currency} ({self.status})>"
