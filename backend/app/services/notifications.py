"""Notification creation.

notify() only calls db.add() - it deliberately does not commit. Every call
site already has its own commit at the end of its request (funding an
escrow, deciding a milestone, resolving a dispute...), and a notification
failing to persist should never be a reason for that surrounding action to
roll back or for the caller to manage a second transaction. If the caller's
commit fails, the notification correctly fails with it.
"""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.models.enums import NotificationType
from app.models.notification import Notification


def notify(
    db: Session,
    user_id: uuid.UUID,
    notification_type: NotificationType,
    message: str,
    link: str | None = None,
) -> Notification:
    notification = Notification(
        user_id=user_id, type=notification_type, message=message, link=link
    )
    db.add(notification)
    return notification
