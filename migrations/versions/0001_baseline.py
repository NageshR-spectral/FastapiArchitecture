"""baseline schema — to_do_tasks + test_notifications

Revision ID: 0001_baseline
Revises:
Create Date: 2026-04-21

Mirrors the DDL historically managed via `src/infrastructure/queries/*.xml`.
Promotes `test_notifications.created_at` from `TIMESTAMP` to `TIMESTAMPTZ`
so it matches the `NOW()` default used by repositories.
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0001_baseline"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "to_do_tasks",
        sa.Column("id", postgresql.UUID(as_uuid=False), primary_key=True, nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("due_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("priority", sa.Integer(), nullable=True),
        sa.Column(
            "is_completed",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index("ix_to_do_tasks_created_at", "to_do_tasks", ["created_at"])

    op.create_table(
        "test_notifications",
        sa.Column("id", postgresql.UUID(as_uuid=False), primary_key=True, nullable=False),
        sa.Column("recipient", sa.Text(), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("channel", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index(
        "ix_test_notifications_created_at", "test_notifications", ["created_at"]
    )


def downgrade() -> None:
    op.drop_index("ix_test_notifications_created_at", table_name="test_notifications")
    op.drop_table("test_notifications")
    op.drop_index("ix_to_do_tasks_created_at", table_name="to_do_tasks")
    op.drop_table("to_do_tasks")
