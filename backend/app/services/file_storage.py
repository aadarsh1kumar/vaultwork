"""File storage abstraction.

The MVP ships with a mock backend that "stores" a file by recording its
metadata and generating a stable pseudo-URL, so upload flows are fully
testable without live Cloudinary credentials. When CLOUDINARY_URL is wired
up, swap `get_file_storage()` to return a `CloudinaryStorage` implementing
the same interface — nothing in the routes needs to change.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Protocol

from app.core.config import settings


@dataclass
class UploadResult:
    url: str
    size_bytes: int


class FileStorage(Protocol):
    def upload(self, content: bytes, filename: str, content_type: str | None) -> UploadResult: ...


class MockFileStorage:
    """Doesn't persist bytes anywhere durable — fine for the MVP where the
    goal is exercising the submission workflow, not real file hosting."""

    def upload(self, content: bytes, filename: str, content_type: str | None) -> UploadResult:
        fake_id = uuid.uuid4().hex[:16]
        url = f"https://mock-storage.local/uploads/{fake_id}/{filename}"
        return UploadResult(url=url, size_bytes=len(content))


def get_file_storage() -> FileStorage:
    if settings.CLOUDINARY_URL:
        raise NotImplementedError(
            "CLOUDINARY_URL is configured but the live storage backend isn't wired up "
            "yet. This lands alongside the rest of the Files integration — see README."
        )
    return MockFileStorage()
