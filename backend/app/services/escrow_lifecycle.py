"""Escrow funding confirmation.

A Razorpay payment can be confirmed two ways: the frontend forwards the
Checkout callback to POST /milestones/{id}/fund/verify, or Razorpay's
webhook hits POST /payments/webhook independently (and will, since
webhooks are the reliable source of truth; the frontend call can fail to
fire if the user closes the tab right after paying). Both paths must do
the exact same thing and be safe to call twice, so it lives here once.
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models.enums import EscrowStatus, MilestoneStatus, PaymentStatus, ProjectStatus
from app.models.escrow import Escrow
from app.models.payment import Payment


def confirm_escrow_funding(payment: Payment, db: Session) -> Escrow | None:
    """Marks a pending escrow-funding Payment as successful, creates its
    Escrow, and advances the milestone/project. Returns the Escrow, or None
    if the payment wasn't in a confirmable state (already confirmed, or
    has no milestone) - callers should treat None as "nothing to do", not
    an error, since both call sites can race on the same payment.
    """
    if payment.status != PaymentStatus.PENDING:
        return payment.milestone.escrow if payment.milestone else None

    milestone = payment.milestone
    if milestone is None:
        return None

    payment.status = PaymentStatus.SUCCESS

    escrow = Escrow(
        milestone_id=milestone.id,
        amount_held=payment.amount,
        status=EscrowStatus.HELD,
        funded_at=datetime.now(timezone.utc),
    )
    db.add(escrow)

    milestone.status = MilestoneStatus.FUNDED
    if milestone.project.status == ProjectStatus.DRAFT:
        milestone.project.status = ProjectStatus.ACTIVE

    db.commit()
    db.refresh(escrow)
    return escrow


def mark_funding_failed(payment: Payment, db: Session) -> None:
    if payment.status == PaymentStatus.PENDING:
        payment.status = PaymentStatus.FAILED
        db.commit()
