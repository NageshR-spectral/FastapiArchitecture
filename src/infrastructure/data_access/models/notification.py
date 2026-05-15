from datetime import datetime

from sqlalchemy import DateTime, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from src.infrastructure.data_access.models.base import Base


class NotificationORM(Base):
    """Mirrors the `test_notifications` table managed via XML queries.

    Note: the XML DDL declares `created_at TIMESTAMP` (naive). We promote it
    to `TIMESTAMPTZ` here because repositories insert with `NOW()` and
    Postgres `NOW()` returns a `timestamptz`. Future migrations will keep
    this consistent.
    """

    __tablename__ = "test_notifications"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True)
    recipient: Mapped[str] = mapped_column(Text, nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    channel: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
