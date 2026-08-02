import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict

from app.models.enums import EscrowStatus, PaymentStatus, PaymentType


class EscrowOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    milestone_id: uuid.UUID
    amount_held: Decimal
    status: EscrowStatus
    funded_at: datetime | None
    released_at: datetime | None


class PaymentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    milestone_id: uuid.UUID | None
    payer_id: uuid.UUID
    payee_id: uuid.UUID | None
    amount: Decimal
    currency: str
    type: PaymentType
    status: PaymentStatus


class FundOrderOut(BaseModel):
    """What the frontend needs to open Razorpay Checkout: an order to pay
    against, plus the public key_id (never the secret)."""

    payment_id: uuid.UUID
    milestone_id: uuid.UUID
    order_id: str
    amount: Decimal
    currency: str
    key_id: str
    is_mock: bool = False


class FundVerifyRequest(BaseModel):
    """The three values Razorpay Checkout returns to the frontend on
    success, forwarded here so the backend can verify them before trusting
    that the escrow was actually funded."""

    razorpay_order_id: str
    razorpay_payment_id: str
    razorpay_signature: str
