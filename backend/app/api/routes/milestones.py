import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import get_assigned_milestone, get_owned_milestone, get_participant_milestone
from app.db.session import get_db
from app.models.enums import (
    EscrowStatus,
    MilestoneStatus,
    NotificationType,
    PaymentStatus,
    PaymentType,
)
from app.models.escrow import Escrow
from app.models.file_asset import FileAsset
from app.models.milestone import Milestone
from app.models.payment import Payment
from app.schemas.escrow import EscrowOut, FundOrderOut, FundVerifyRequest
from app.schemas.file_asset import FileAssetOut
from app.schemas.milestone import MilestoneDecision, MilestoneOut, MilestoneSubmit, MilestoneUpdate
from app.services.ai_verifier import AIVerifierError, analyze_submission
from app.services.escrow_lifecycle import confirm_escrow_funding, mark_funding_failed
from app.services.file_storage import get_file_storage
from app.services.notifications import notify
from app.services.payment_gateway import (
    MockPaymentGateway,
    PaymentGatewayError,
    compute_mock_signature,
    get_payment_gateway,
)
from app.services.project_lifecycle import recompute_project_status

router = APIRouter(prefix="/api/v1/milestones", tags=["milestones"])

_EDITABLE_STATUSES = {MilestoneStatus.PENDING}
_REVIEWABLE_STATUSES = {MilestoneStatus.SUBMITTED, MilestoneStatus.IN_REVIEW}
_SUBMITTABLE_STATUSES = {MilestoneStatus.FUNDED, MilestoneStatus.REVISION_REQUESTED}
_DECISION_STATUS_MAP = {
    "approved": MilestoneStatus.APPROVED,
    "revision_requested": MilestoneStatus.REVISION_REQUESTED,
    "rejected": MilestoneStatus.REJECTED,
}
_MAX_UPLOAD_BYTES = 25 * 1024 * 1024  # 25 MB


def _run_ai_verification(milestone: Milestone, db: Session) -> None:
    """Best-effort AI verification: on success, populate the AI fields and
    advance status to IN_REVIEW. On failure, leave the milestone exactly as
    it was (still SUBMITTED, reviewable by the client either way) — AI being
    unavailable should never block a freelancer's submission or a client's
    ability to review it manually.
    """
    try:
        result = analyze_submission(
            milestone_title=milestone.title,
            milestone_description=milestone.description,
            submission_notes=milestone.submission_notes or "",
            repo_url=milestone.repo_url,
            file_names=[f.file_name for f in milestone.files],
        )
    except AIVerifierError:
        return

    milestone.ai_progress_score = result.progress_score
    milestone.ai_recommendation = result.recommendation
    milestone.ai_analysis_summary = result.summary
    milestone.status = MilestoneStatus.IN_REVIEW
    db.commit()
    db.refresh(milestone)


@router.patch("/{milestone_id}", response_model=MilestoneOut)
def update_milestone(
    payload: MilestoneUpdate,
    milestone: Milestone = Depends(get_owned_milestone),
    db: Session = Depends(get_db),
) -> Milestone:
    if milestone.status not in _EDITABLE_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Milestone cannot be edited once it is {milestone.status.value}",
        )

    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(milestone, field, value)

    db.commit()
    db.refresh(milestone)
    return milestone


@router.post(
    "/{milestone_id}/fund", response_model=FundOrderOut, status_code=status.HTTP_201_CREATED
)
def create_funding_order(
    milestone: Milestone = Depends(get_owned_milestone),
    db: Session = Depends(get_db),
) -> FundOrderOut:
    """Creates a payment order for the frontend to open Razorpay Checkout
    against. This does NOT fund the escrow yet - nothing is confirmed until
    the payment is verified via POST /fund/verify (client-forwarded) or the
    Razorpay webhook (server-to-server), whichever arrives first."""
    if milestone.status != MilestoneStatus.PENDING:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Milestone must be pending to fund escrow (currently {milestone.status.value})",
        )

    gateway = get_payment_gateway()
    try:
        order = gateway.create_order(
            amount=milestone.amount,
            currency=milestone.project.currency,
            receipt=str(milestone.id),
        )
    except PaymentGatewayError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY, detail=f"Payment order creation failed: {exc}"
        ) from exc

    payment = Payment(
        milestone_id=milestone.id,
        payer_id=milestone.project.client_id,
        payee_id=None,
        amount=milestone.amount,
        currency=milestone.project.currency,
        type=PaymentType.ESCROW_FUNDING,
        status=PaymentStatus.PENDING,
        razorpay_order_id=order.order_id,
    )
    db.add(payment)
    db.commit()
    db.refresh(payment)

    return FundOrderOut(
        payment_id=payment.id,
        milestone_id=milestone.id,
        order_id=order.order_id,
        amount=order.amount,
        currency=order.currency,
        key_id=order.key_id,
        is_mock=isinstance(gateway, MockPaymentGateway),
    )


@router.post("/{milestone_id}/fund/dev-simulate", response_model=EscrowOut)
def dev_simulate_payment(
    milestone: Milestone = Depends(get_owned_milestone),
    db: Session = Depends(get_db),
) -> Escrow:
    """Dev/test convenience only: completes the mock Checkout flow without a
    browser. Real Razorpay signature verification requires the account's key
    secret, which never reaches the frontend - so a real payment can't be
    simulated this way, and this endpoint refuses to run unless the mock
    gateway is active (i.e. no RAZORPAY_KEY_ID/SECRET configured). This is
    what lets the frontend demo the full funding flow without a Razorpay
    account; it is not something a production deployment should expose to
    real users, since it exists purely to substitute for a browser completing
    real Checkout."""
    gateway = get_payment_gateway()
    if not isinstance(gateway, MockPaymentGateway):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Payment simulation is only available when using the mock gateway "
            "(no Razorpay credentials configured)",
        )

    payment = (
        db.query(Payment)
        .filter(
            Payment.milestone_id == milestone.id,
            Payment.type == PaymentType.ESCROW_FUNDING,
            Payment.status == PaymentStatus.PENDING,
        )
        .order_by(Payment.created_at.desc())
        .first()
    )
    if payment is None or payment.razorpay_order_id is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No pending funding order found for this milestone",
        )

    fake_payment_id = f"pay_devsim_{uuid.uuid4().hex[:16]}"
    payment.razorpay_payment_id = fake_payment_id
    payment.razorpay_signature = compute_mock_signature(payment.razorpay_order_id, fake_payment_id)

    escrow = confirm_escrow_funding(payment, db)
    if escrow is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Simulated payment could not be confirmed",
        )
    return escrow


@router.post("/{milestone_id}/fund/verify", response_model=EscrowOut)
def verify_funding_payment(
    payload: FundVerifyRequest,
    milestone: Milestone = Depends(get_owned_milestone),
    db: Session = Depends(get_db),
) -> Escrow:
    payment = (
        db.query(Payment)
        .filter(
            Payment.milestone_id == milestone.id,
            Payment.razorpay_order_id == payload.razorpay_order_id,
            Payment.type == PaymentType.ESCROW_FUNDING,
        )
        .order_by(Payment.created_at.desc())
        .first()
    )
    if payment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No matching funding order found for this milestone",
        )
    if payment.status != PaymentStatus.PENDING:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"This payment was already {payment.status.value}",
        )

    gateway = get_payment_gateway()
    signature_valid = gateway.verify_signature(
        order_id=payload.razorpay_order_id,
        payment_id=payload.razorpay_payment_id,
        signature=payload.razorpay_signature,
    )
    if not signature_valid:
        mark_funding_failed(payment, db)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Payment signature verification failed",
        )

    payment.razorpay_payment_id = payload.razorpay_payment_id
    payment.razorpay_signature = payload.razorpay_signature

    escrow = confirm_escrow_funding(payment, db)
    if escrow is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Payment verified but escrow could not be created",
        )
    return escrow


@router.post("/{milestone_id}/decision", response_model=MilestoneOut)
def decide_milestone(
    payload: MilestoneDecision,
    milestone: Milestone = Depends(get_owned_milestone),
    db: Session = Depends(get_db),
) -> Milestone:
    if milestone.status not in _REVIEWABLE_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Milestone isn't awaiting review (currently {milestone.status.value})",
        )

    new_status = _DECISION_STATUS_MAP[payload.decision]
    milestone.status = new_status
    milestone.client_decision_notes = payload.notes
    milestone.decided_at = datetime.now(timezone.utc)

    if milestone.project.freelancer_id is not None:
        if new_status == MilestoneStatus.APPROVED:
            notify(
                db,
                milestone.project.freelancer_id,
                NotificationType.MILESTONE_APPROVED,
                f"Your submission for \"{milestone.title}\" was approved.",
                link=f"/freelancer/projects/{milestone.project_id}",
            )
        elif new_status == MilestoneStatus.REVISION_REQUESTED:
            notify(
                db,
                milestone.project.freelancer_id,
                NotificationType.REVISION_REQUESTED,
                f"Revisions were requested for \"{milestone.title}\".",
                link=f"/freelancer/projects/{milestone.project_id}",
            )
        elif new_status == MilestoneStatus.REJECTED:
            notify(
                db,
                milestone.project.freelancer_id,
                NotificationType.MILESTONE_REJECTED,
                f"Your submission for \"{milestone.title}\" was rejected.",
                link=f"/freelancer/projects/{milestone.project_id}",
            )

    if new_status == MilestoneStatus.APPROVED:
        if milestone.escrow is None or milestone.escrow.status != EscrowStatus.HELD:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Milestone has no funded escrow to release",
            )
        milestone.escrow.status = EscrowStatus.RELEASED
        milestone.escrow.released_at = datetime.now(timezone.utc)

        release_payment = Payment(
            milestone_id=milestone.id,
            payer_id=milestone.project.client_id,
            payee_id=milestone.project.freelancer_id,
            amount=milestone.amount,
            currency=milestone.project.currency,
            type=PaymentType.MILESTONE_RELEASE,
            status=PaymentStatus.SUCCESS,
        )
        db.add(release_payment)

        if milestone.project.freelancer_id is not None:
            notify(
                db,
                milestone.project.freelancer_id,
                NotificationType.PAYMENT_RELEASED,
                f"{milestone.amount} {milestone.project.currency} was released for "
                f"\"{milestone.title}\".",
                link=f"/freelancer/projects/{milestone.project_id}",
            )

        recompute_project_status(milestone.project)

    db.commit()
    db.refresh(milestone)
    return milestone


@router.post(
    "/{milestone_id}/files", response_model=FileAssetOut, status_code=status.HTTP_201_CREATED
)
async def upload_milestone_file(
    file: UploadFile,
    milestone: Milestone = Depends(get_assigned_milestone),
    db: Session = Depends(get_db),
) -> FileAsset:
    if milestone.status not in _SUBMITTABLE_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Files can only be uploaded while work is in progress "
            f"(currently {milestone.status.value})",
        )

    content = await file.read()
    if len(content) > _MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="File exceeds the 25MB upload limit",
        )

    storage = get_file_storage()
    result = storage.upload(content, file.filename or "upload", file.content_type)

    file_asset = FileAsset(
        milestone_id=milestone.id,
        uploaded_by_id=milestone.project.freelancer_id,
        file_name=file.filename or "upload",
        file_url=result.url,
        content_type=file.content_type,
        size_bytes=result.size_bytes,
    )
    db.add(file_asset)
    db.commit()
    db.refresh(file_asset)
    return file_asset


@router.get("/{milestone_id}/files", response_model=list[FileAssetOut])
def list_milestone_files(
    milestone: Milestone = Depends(get_participant_milestone),
) -> list[FileAsset]:
    return milestone.files


@router.post("/{milestone_id}/submit", response_model=MilestoneOut)
def submit_milestone(
    payload: MilestoneSubmit,
    milestone: Milestone = Depends(get_assigned_milestone),
    db: Session = Depends(get_db),
) -> Milestone:
    if milestone.status not in _SUBMITTABLE_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Milestone cannot be submitted from status {milestone.status.value}",
        )

    milestone.submission_notes = payload.submission_notes
    milestone.repo_url = payload.repo_url
    milestone.submitted_at = datetime.now(timezone.utc)
    # Clear any AI analysis from a prior (e.g. pre-revision) submission so the
    # client never reviews stale AI output against new work.
    milestone.ai_progress_score = None
    milestone.ai_recommendation = None
    milestone.ai_analysis_summary = None
    milestone.status = MilestoneStatus.SUBMITTED

    notify(
        db,
        milestone.project.client_id,
        NotificationType.MILESTONE_SUBMITTED,
        f"\"{milestone.title}\" was submitted for review.",
        link=f"/projects/{milestone.project_id}",
    )

    db.commit()
    db.refresh(milestone)

    _run_ai_verification(milestone, db)
    return milestone


@router.post("/{milestone_id}/verify", response_model=MilestoneOut)
def verify_milestone(
    milestone: Milestone = Depends(get_participant_milestone),
    db: Session = Depends(get_db),
) -> Milestone:
    """(Re-)run AI progress verification on demand — useful if it failed or
    wasn't configured at submit time, or to refresh after new files land."""
    if milestone.status not in _REVIEWABLE_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Milestone isn't awaiting review (currently {milestone.status.value})",
        )

    _run_ai_verification(milestone, db)
    return milestone
