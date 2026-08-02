import enum


class UserRole(str, enum.Enum):
    CLIENT = "client"
    FREELANCER = "freelancer"
    ADMIN = "admin"


class ProjectStatus(str, enum.Enum):
    DRAFT = "draft"
    ACTIVE = "active"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    DISPUTED = "disputed"


class MilestoneStatus(str, enum.Enum):
    PENDING = "pending"          # created, not yet funded
    FUNDED = "funded"            # escrow funded, freelancer can work
    SUBMITTED = "submitted"      # freelancer submitted deliverable
    IN_REVIEW = "in_review"      # AI analysis complete, awaiting client decision
    APPROVED = "approved"        # client approved, payment released
    REVISION_REQUESTED = "revision_requested"
    REJECTED = "rejected"
    DISPUTED = "disputed"


class EscrowStatus(str, enum.Enum):
    HELD = "held"
    RELEASED = "released"
    REFUNDED = "refunded"


class PaymentStatus(str, enum.Enum):
    PENDING = "pending"
    SUCCESS = "success"
    FAILED = "failed"
    REFUNDED = "refunded"


class PaymentType(str, enum.Enum):
    ESCROW_FUNDING = "escrow_funding"
    MILESTONE_RELEASE = "milestone_release"
    REFUND = "refund"


class DisputeStatus(str, enum.Enum):
    OPEN = "open"
    UNDER_REVIEW = "under_review"
    RESOLVED_CLIENT = "resolved_client"
    RESOLVED_FREELANCER = "resolved_freelancer"
    CLOSED = "closed"


class NotificationType(str, enum.Enum):
    MILESTONE_SUBMITTED = "milestone_submitted"
    MILESTONE_APPROVED = "milestone_approved"
    MILESTONE_REJECTED = "milestone_rejected"
    REVISION_REQUESTED = "revision_requested"
    PAYMENT_RELEASED = "payment_released"
    DISPUTE_OPENED = "dispute_opened"
    DISPUTE_RESOLVED = "dispute_resolved"
    PROJECT_CREATED = "project_created"
    FREELANCER_ASSIGNED = "freelancer_assigned"


class AIRecommendation(str, enum.Enum):
    COMPLETE = "complete"
    PARTIAL = "partial"
    NEEDS_REVISION = "needs_revision"
