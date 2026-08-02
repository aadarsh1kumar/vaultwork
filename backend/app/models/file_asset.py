import uuid

from sqlalchemy import BigInteger, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base
from app.models.mixins import TimestampMixin, UUIDPKMixin
from app.models.types import GUID


class FileAsset(Base, UUIDPKMixin, TimestampMixin):
    __tablename__ = "files"

    milestone_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), ForeignKey("milestones.id"), nullable=True
    )
    uploaded_by_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("users.id"), nullable=False
    )

    file_name: Mapped[str] = mapped_column(String(512), nullable=False)
    file_url: Mapped[str] = mapped_column(String(1024), nullable=False)
    content_type: Mapped[str | None] = mapped_column(String(255), nullable=True)
    size_bytes: Mapped[int | None] = mapped_column(BigInteger, nullable=True)

    milestone = relationship("Milestone", back_populates="files")
    uploaded_by = relationship("User", back_populates="uploaded_files")

    def __repr__(self) -> str:  # pragma: no cover
        return f"<FileAsset {self.file_name}>"
