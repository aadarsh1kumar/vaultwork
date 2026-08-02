"""Project-level status recomputation.

Kept as a single shared function because more than one code path resolves
a milestone (the client's normal decision endpoint, and an admin resolving
a dispute) and both need to answer the same question afterward: is this
project still active, or is every milestone now settled?
"""

from __future__ import annotations

from app.models.enums import MilestoneStatus, ProjectStatus
from app.models.project import Project

_TERMINAL_STATUSES = {MilestoneStatus.APPROVED, MilestoneStatus.REJECTED}


def recompute_project_status(project: Project) -> None:
    """Mutates project.status in place based on its milestones' current
    statuses. Does not commit - callers own the transaction."""
    if project.status == ProjectStatus.CANCELLED:
        return  # cancellation is final, never auto-recomputed away

    if not project.milestones:
        return

    if all(m.status in _TERMINAL_STATUSES for m in project.milestones):
        project.status = ProjectStatus.COMPLETED
    elif any(m.status == MilestoneStatus.DISPUTED for m in project.milestones):
        project.status = ProjectStatus.DISPUTED
    elif project.status in (ProjectStatus.DISPUTED, ProjectStatus.COMPLETED):
        # Was disputed/completed but no longer meets that bar (e.g. a
        # dispute just got resolved) - fall back to active.
        project.status = ProjectStatus.ACTIVE
