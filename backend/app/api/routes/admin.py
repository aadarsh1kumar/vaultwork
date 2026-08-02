import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import require_role
from app.db.session import get_db
from app.models.dispute import Dispute
from app.models.enums import (
    DisputeStatus,
    EscrowStatus,
    MilestoneStatus,
    NotificationType,
    PaymentStatus,
    PaymentType,
    UserRole,
)
from app.models.milestone import Milestone
from app.models.payment import Payment
from app.models.project import Project
from app.models.user import User
from app.schemas.admin import (
    AdminProjectOut,
    AdminUserOut,
    DisputeResolutionRequest,
    UserActiveStatusUpdate,
)
from app.schemas.dispute import DisputeOut
from app.services.notifications import notify
from app.services.project_lifecycle import recompute_project_status

router = APIRouter(
    prefix="/api/v1/admin", tags=["admin"], dependencies=[Depends(require_role(UserRole.ADMIN))]
)


@router.get("/users", response_model=list[AdminUserOut])
def list_users(
    role: UserRole | None = None,
    skip: int = 0,
    limit: int = 50,
    db: Session = Depends(get_db),
) -> list[User]:
    query = db.query(User)
    if role is not None:
        query = query.filter(User.role == role)
    return query.order_by(User.created_at.desc()).offset(skip).limit(min(limit, 200)).all()


@router.get("/users/{user_id}", response_model=AdminUserOut)
def get_user(user_id: uuid.UUID, db: Session = Depends(get_db)) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return user


@router.patch("/users/{user_id}/active-status", response_model=AdminUserOut)
def set_user_active_status(
    user_id: uuid.UUID, payload: UserActiveStatusUpdate, db: Session = Depends(get_db)
) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    if user.role == UserRole.ADMIN and not payload.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot deactivate an admin account"
        )
    user.is_active = payload.is_active
    db.commit()
    db.refresh(user)
    return user


@router.get("/projects", response_model=list[AdminProjectOut])
def list_all_projects(
    skip: int = 0, limit: int = 50, db: Session = Depends(get_db)
) -> list[Project]:
    return (
        db.query(Project)
        .order_by(Project.created_at.desc())
        .offset(skip)
        .limit(min(limit, 200))
        .all()
    )


@router.get("/projects/{project_id}", response_model=AdminProjectOut)
def get_project(project_id: uuid.UUID, db: Session = Depends(get_db)) -> Project:
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    return project


@router.get("/disputes", response_model=list[DisputeOut])
def list_all_disputes(
    dispute_status: DisputeStatus | None = None,
    skip: int = 0,
    limit: int = 50,
    db: Session = Depends(get_db),
) -> list[Dispute]:
    query = db.query(Dispute)
    if dispute_status is not None:
        query = query.filter(Dispute.status == dispute_status)
    return query.order_by(Dispute.created_at.desc()).offset(skip).limit(min(limit, 200)).all()


@router.get("/disputes/{dispute_id}", response_model=DisputeOut)
def get_dispute(dispute_id: uuid.UUID, db: Session = Depends(get_db)) -> Dispute:
    dispute = db.get(Dispute, dispute_id)
    if dispute is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dispute not found")
    return dispute


@router.post("/disputes/{dispute_id}/resolve", response_model=DisputeOut)
def resolve_dispute(
    dispute_id: uuid.UUID, payload: DisputeResolutionRequest, db: Session = Depends(get_db)
) -> Dispute:
    """Resolve a dispute. This is the one admin action in the whole platform
    that can move money outside the normal client-approves-a-milestone flow,
    so every branch below is explicit about exactly what it does to the
    escrow and who gets paid — nothing here is implicit or inferred."""
    dispute = db.get(Dispute, dispute_id)
    if dispute is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dispute not found")
    if dispute.status not in (DisputeStatus.OPEN, DisputeStatus.UNDER_REVIEW):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Dispute is already {dispute.status.value}",
        )

    milestone = db.get(Milestone, dispute.milestone_id) if dispute.milestone_id else None
    project = db.get(Project, dispute.project_id)
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    if payload.resolution in ("release_to_freelancer", "refund_to_client"):
        if milestone is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This is a project-level dispute with no milestone; only 'dismissed' "
                "is valid here since there's no escrow to move",
            )
        if milestone.escrow is None or milestone.escrow.status != EscrowStatus.HELD:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This milestone has no held escrow to resolve",
            )

        now = datetime.now(timezone.utc)
        if payload.resolution == "release_to_freelancer":
            milestone.escrow.status = EscrowStatus.RELEASED
            milestone.escrow.released_at = now
            milestone.status = MilestoneStatus.APPROVED
            db.add(
                Payment(
                    milestone_id=milestone.id,
                    payer_id=project.client_id,
                    payee_id=project.freelancer_id,
                    amount=milestone.amount,
                    currency=project.currency,
                    type=PaymentType.MILESTONE_RELEASE,
                    status=PaymentStatus.SUCCESS,
                )
            )
            dispute.status = DisputeStatus.RESOLVED_FREELANCER
        else:
            milestone.escrow.status = EscrowStatus.REFUNDED
            milestone.escrow.released_at = now
            milestone.status = MilestoneStatus.REJECTED
            db.add(
                Payment(
                    milestone_id=milestone.id,
                    payer_id=project.client_id,
                    payee_id=project.client_id,
                    amount=milestone.amount,
                    currency=project.currency,
                    type=PaymentType.REFUND,
                    status=PaymentStatus.SUCCESS,
                )
            )
            dispute.status = DisputeStatus.RESOLVED_CLIENT
    else:
        dispute.status = DisputeStatus.CLOSED
        if milestone is not None and milestone.status == MilestoneStatus.DISPUTED:
            # No money moved; put the milestone back where it was before the
            # dispute so the normal client-decision flow can pick it back up.
            milestone.status = (
                MilestoneStatus.SUBMITTED if milestone.submitted_at else MilestoneStatus.FUNDED
            )

    dispute.admin_resolution_notes = payload.admin_resolution_notes
    dispute.resolved_at = datetime.now(timezone.utc)

    recompute_project_status(project)

    for participant_id in (project.client_id, project.freelancer_id):
        if participant_id is not None:
            notify(
                db,
                participant_id,
                NotificationType.DISPUTE_RESOLVED,
                f"The dispute on \"{project.title}\" was resolved: {payload.resolution}.",
                link=f"/projects/{project.id}",
            )
    if payload.resolution == "release_to_freelancer" and project.freelancer_id is not None:
        notify(
            db,
            project.freelancer_id,
            NotificationType.PAYMENT_RELEASED,
            f"{milestone.amount} {project.currency} was released following dispute resolution."
            if milestone
            else "A payment was released following dispute resolution.",
            link=f"/freelancer/projects/{project.id}",
        )

    db.commit()
    db.refresh(dispute)
    return dispute
