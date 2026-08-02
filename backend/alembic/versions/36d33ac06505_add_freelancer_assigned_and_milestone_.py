"""add freelancer_assigned and milestone_rejected notification types

Revision ID: 36d33ac06505
Revises: 274d72bc3bbe
Create Date: 2026-07-31 02:44:38.395054

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
import app.models.types


# revision identifiers, used by Alembic.
revision: str = '36d33ac06505'
down_revision: Union[str, Sequence[str], None] = '274d72bc3bbe'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema.

    SQLite (used in dev/tests) doesn't enforce this Enum column at the DB
    level - SQLAlchemy validates it in Python, so autogenerate found nothing
    to change there. Postgres uses a native ENUM type though, and adding a
    value to it requires an explicit ALTER TYPE (values can't be dropped
    without recreating the type, hence no matching downgrade of the type
    itself). Guarded to only run on Postgres so this migration stays a
    no-op in the dev/test SQLite environment where it was generated.
    """
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        # SQLAlchemy's Enum(SomePyEnum) stores the Python member *names*
        # (e.g. MILESTONE_REJECTED), not their .value strings - matches
        # every other enum column in the initial migration.
        op.execute("ALTER TYPE notificationtype ADD VALUE IF NOT EXISTS 'MILESTONE_REJECTED'")
        op.execute("ALTER TYPE notificationtype ADD VALUE IF NOT EXISTS 'FREELANCER_ASSIGNED'")


def downgrade() -> None:
    """Downgrade schema.

    Postgres doesn't support removing a value from an existing ENUM type
    without recreating it (and reassigning every column that uses it), so
    this is intentionally not reversed here. If a rollback is ever needed,
    it has to be a deliberate, hand-written migration - not an automatic one.
    """
    pass
