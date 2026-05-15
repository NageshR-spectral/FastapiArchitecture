import uuid
import logging
from typing import List, Optional

from src.domain.entities.notification import Notification
from src.application.common.interfaces.INotifications import INotificationRepository

logger = logging.getLogger(__name__)


class NotificationRepository(INotificationRepository):
    """Implements the INotificationRepository interface for managing notifications."""

    def __init__(self, executor) -> None:
        self.executor = executor

    # -------------------------------------------------------------------------
    async def save_notification(
        self,
        recipient:       str,
        message:         str,
        channel:         str,
        idempotency_key: str | None = None,
    ) -> Notification:
        """Persist a new notification and return the domain entity."""
        new_id = str(uuid.uuid4())
        status = "created"

        params = {
            "id":        new_id,
            "recipient": recipient,
            "message":   message,
            "channel":   channel,
            "status":    status,
        }
        await self.executor.execute_write("SaveNotification", params)
        logger.debug("Notification %s saved for %s via %s", new_id, recipient, channel)

        return Notification(
            id=new_id,
            recipient=recipient,
            message=message,
            channel=channel,
            status=status,
        )

    # -------------------------------------------------------------------------
    async def get_notification(self, id: str) -> Optional[Notification]:
        """Retrieve a single notification by its UUID."""
        row = await self.executor.execute_read("GetNotificationById", {"id": id})
        return Notification(**row) if row else None

    # -------------------------------------------------------------------------
    async def get_all_notifications(
        self,
        limit:  int = 50,
        offset: int = 0,
    ) -> List[Notification]:
        """
        Return a paginated list of notifications ordered by created_at DESC.

        Always pass explicit limit/offset — never do a full table scan.
        """
        rows = await self.executor.execute_read_many(
            "GetAllNotificationsPaginated",
            {"limit": limit, "offset": offset},
        )
        return [Notification(**row) for row in rows]
