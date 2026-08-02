from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_owned_project, require_role
from app.db.session import get_db
from app.models.enums import NotificationType, ProjectStatus, UserRole
from app.models.milestone import Milestone
from app.models.project import Project
from app.models.user import User
from app.schemas.milestone import MilestoneGenerateRequest, MilestoneGenerateResponse, MilestoneOut
from app.schemas.project import (
    ProjectAssignFreelancer,
    ProjectCreate,
    ProjectDetailOut,
    ProjectOut,
)
from app.services.ai_planner import AIPlannerError, generate_milestones
from app.services.notifications import notify

router = APIRouter(prefix="/api/v1/projects", tags=["projects"])


@router.post("", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
def create_project(
    payload: ProjectCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.CLIENT)),
) -> Project:
    project = Project(
        title=payload.title,
        description=payload.description,
        total_budget=payload.total_budget,
        currency=payload.currency.upper(),
        client_id=current_user.id,
        status=ProjectStatus.DRAFT,
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


@router.get("", response_model=list[ProjectOut])
def list_my_projects(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.CLIENT)),
) -> list[Project]:
    return (
        db.query(Project)
        .filter(Project.client_id == current_user.id)
        .order_by(Project.created_at.desc())
        .all()
    )


@router.get("/{project_id}", response_model=ProjectDetailOut)
def get_project(project: Project = Depends(get_owned_project)) -> Project:
    return project


@router.post("/{project_id}/milestones/generate", response_model=MilestoneGenerateResponse)
def generate_project_milestones(
    payload: MilestoneGenerateRequest,
    project: Project = Depends(get_owned_project),
    db: Session = Depends(get_db),
) -> MilestoneGenerateResponse:
    if project.status != ProjectStatus.DRAFT:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Milestones can only be (re)generated while the project is still in draft "
            "(i.e. before any milestone has been funded)",
        )

    try:
        plan = generate_milestones(project.description, project.total_budget)
    except AIPlannerError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"AI milestone generation failed: {exc}",
        ) from exc

    # Re-generating replaces any previous (unfunded) draft milestones.
    db.query(Milestone).filter(Milestone.project_id == project.id).delete()

    milestones: list[Milestone] = []
    for index, plan_item in enumerate(plan.milestones):
        milestone = Milestone(
            project_id=project.id,
            title=plan_item.title,
            description=plan_item.description,
            order_index=index,
            amount=plan_item.amount,
            payment_percentage=plan_item.payment_percentage,
        )
        db.add(milestone)
        milestones.append(milestone)

    project.ai_estimated_duration_days = plan.estimated_duration_days
    project.ai_planner_raw_response = plan.raw_response

    db.commit()
    for milestone in milestones:
        db.refresh(milestone)

    return MilestoneGenerateResponse(
        milestones=[MilestoneOut.model_validate(m) for m in milestones],
        ai_generated=plan.ai_generated,
        estimated_duration_days=plan.estimated_duration_days,
    )


@router.post("/{project_id}/assign-freelancer", response_model=ProjectOut)
def assign_freelancer(
    payload: ProjectAssignFreelancer,
    project: Project = Depends(get_owned_project),
    db: Session = Depends(get_db),
) -> Project:
    freelancer = db.get(User, payload.freelancer_id)
    if freelancer is None or freelancer.role != UserRole.FREELANCER:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No freelancer account found with that ID",
        )

    project.freelancer_id = freelancer.id
    notify(
        db,
        freelancer.id,
        NotificationType.FREELANCER_ASSIGNED,
        f"You've been assigned to the project \"{project.title}\".",
        link=f"/freelancer/projects/{project.id}",
    )
    db.commit()
    db.refresh(project)
    return project
