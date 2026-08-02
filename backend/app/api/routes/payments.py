"""Razorpay webhook.

This is the reliable confirmation path: unlike POST /milestones/{id}/fund/verify
(which depends on the frontend successfully forwarding the Checkout
callback), Razorpay calls this endpoint server-to-server regardless of what
happens in the user's browser afterward. Both paths call the same
confirm_escrow_funding() and are safe to run twice on the same payment -
whichever arrives first wins, the second is a no-op.
"""

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.enums import PaymentStatus, PaymentType
from app.models.payment import Payment
from app.services.escrow_lifecycle import confirm_escrow_funding, mark_funding_failed
from app.services.payment_gateway import verify_webhook_signature

router = APIRouter(prefix="/api/v1/payments", tags=["payments"])


@router.post("/webhook", status_code=status.HTTP_200_OK)
async def razorpay_webhook(
    request: Request,
    x_razorpay_signature: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    if x_razorpay_signature is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing signature")

    raw_body = await request.body()
    if not verify_webhook_signature(raw_body, x_razorpay_signature):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid signature")

    payload = await request.json()
    event = payload.get("event")
    entity = payload.get("payload", {}).get("payment", {}).get("entity", {})
    order_id = entity.get("order_id")
    payment_id = entity.get("id")

    if not order_id:
        return {"status": "ignored"}

    payment = (
        db.query(Payment)
        .filter(Payment.razorpay_order_id == order_id, Payment.type == PaymentType.ESCROW_FUNDING)
        .order_by(Payment.created_at.desc())
        .first()
    )
    if payment is None:
        return {"status": "unknown_order"}

    if event == "payment.captured":
        if payment.status == PaymentStatus.PENDING:
            payment.razorpay_payment_id = payment_id
        confirm_escrow_funding(payment, db)
        return {"status": "confirmed"}

    if event == "payment.failed":
        mark_funding_failed(payment, db)
        return {"status": "marked_failed"}

    return {"status": "ignored"}
