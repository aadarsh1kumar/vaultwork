from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_assigned_project, require_role
from app.db.session import get_db
from app.models.enums import UserRole
from app.models.project import Project
from app.models.user import User
from app.schemas.project import FreelancerProjectSummary, ProjectDetailOut

router = APIRouter(prefix="/api/v1/freelancer", tags=["freelancer"])


@router.get("/projects", response_model=list[FreelancerProjectSummary])
def list_assigned_projects(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.FREELANCER)),
) -> list[Project]:
    return (
        db.query(Project)
        .filter(Project.freelancer_id == current_user.id)
        .order_by(Project.created_at.desc())
        .all()
    )


@router.get("/projects/{project_id}", response_model=ProjectDetailOut)
def get_assigned_project_detail(project: Project = Depends(get_assigned_project)) -> Project:
    return project
