import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_participant_project
from app.db.session import get_db
from app.models.dispute import Dispute
from app.models.enums import DisputeStatus, MilestoneStatus, NotificationType, ProjectStatus
from app.models.milestone import Milestone
from app.models.project import Project
from app.models.user import User
from app.schemas.dispute import DisputeCreate, DisputeOut
from app.services.ai_dispute_assistant import AIDisputeAssistantError, generate_dispute_summary
from app.services.notifications import notify

router = APIRouter(prefix="/api/v1/disputes", tags=["disputes"])


@router.post("", response_model=DisputeOut, status_code=status.HTTP_201_CREATED)
def create_dispute(
    payload: DisputeCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Dispute:
    project = db.get(Project, payload.project_id)
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    if current_user.id not in (project.client_id, project.freelancer_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not a participant on this project",
        )

    milestone: Milestone | None = None
    if payload.milestone_id is not None:
        milestone = db.get(Milestone, payload.milestone_id)
        if milestone is None or milestone.project_id != project.id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Milestone not found on this project",
            )

    dispute = Dispute(
        project_id=project.id,
        milestone_id=milestone.id if milestone else None,
        raised_by_id=current_user.id,
        reason=payload.reason,
        status=DisputeStatus.OPEN,
    )
    db.add(dispute)

    project.status = ProjectStatus.DISPUTED
    if milestone is not None:
        milestone.status = MilestoneStatus.DISPUTED

    other_party_id = (
        project.freelancer_id if current_user.id == project.client_id else project.client_id
    )
    if other_party_id is not None:
        notify(
            db,
            other_party_id,
            NotificationType.DISPUTE_OPENED,
            f"A dispute was opened on \"{project.title}\".",
            link=f"/projects/{project.id}",
        )

    db.commit()
    db.refresh(dispute)

    requirements = milestone.description if milestone else project.description
    submitted_work = (
        f"Notes: {milestone.submission_notes or 'none'}\n"
        f"Repo: {milestone.repo_url or 'none'}\n"
        f"Files: {', '.join(f.file_name for f in milestone.files) or 'none'}"
        if milestone
        else "No specific milestone was disputed; this concerns the project as a whole."
    )
    client_feedback = milestone.client_decision_notes if milestone else None

    try:
        summary, _ai_generated = generate_dispute_summary(
            requirements=requirements,
            submitted_work=submitted_work,
            client_feedback=client_feedback or "",
            dispute_reason=payload.reason,
        )
        dispute.ai_dispute_summary = summary
        db.commit()
        db.refresh(dispute)
    except AIDisputeAssistantError:
        # A dispute must exist even if the AI summary can't be generated —
        # human review (Admin module) doesn't depend on it.
        pass

    return dispute


@router.get("/{dispute_id}", response_model=DisputeOut)
def get_dispute(
    dispute_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Dispute:
    dispute = db.get(Dispute, dispute_id)
    if dispute is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dispute not found")
    project = db.get(Project, dispute.project_id)
    if project is None or current_user.id not in (project.client_id, project.freelancer_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this dispute",
        )
    return dispute


@router.get("/by-project/{project_id}", response_model=list[DisputeOut])
def list_project_disputes(
    project: Project = Depends(get_participant_project),
    db: Session = Depends(get_db),
) -> list[Dispute]:
    return db.query(Dispute).filter(Dispute.project_id == project.id).all()
