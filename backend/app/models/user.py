
from sqlalchemy import Boolean, Enum, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base
from app.models.enums import UserRole
from app.models.mixins import TimestampMixin, UUIDPKMixin


class User(Base, UUIDPKMixin, TimestampMixin):
    __tablename__ = "users"

    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[UserRole] = mapped_column(Enum(UserRole), nullable=False, default=UserRole.CLIENT)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    avatar_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)

    # Relationships
    client_projects = relationship(
        "Project", back_populates="client", foreign_keys="Project.client_id"
    )
    freelancer_projects = relationship(
        "Project", back_populates="freelancer", foreign_keys="Project.freelancer_id"
    )
    notifications = relationship("Notification", back_populates="user")
    uploaded_files = relationship("FileAsset", back_populates="uploaded_by")

    def __repr__(self) -> str:  # pragma: no cover
        return f"<User {self.email} ({self.role})>"
